"""Production CLI for the SPARTA-based SatVAL rule updater."""

from __future__ import annotations

import argparse
import logging
import re

from rich.console import Console
from rich.syntax import Syntax

from . import config as _config_module
from .affected_detector import AffectedDetector
from .differ import RuleDiffer
from .generator import ClaudeBackend, OllamaBackend, RuleGenerator
from .models import DiffStatus, GeneratedRule, ReviewAction, ReviewedRule
from .parser import RulesParser
from .post_apply_sync import sync_after_apply
from .reviewer import Reviewer
from .scraper import SpartaScraper

console = Console()
logger = logging.getLogger(__name__)


def _extract_head_predicates(prolog_text: str) -> set[str]:
    """Extract head predicate names from generated interaction_rule blocks."""
    heads: set[str] = set()
    for rule_m in re.finditer(
        r"interaction_rule\s*\(\s*\((.+->)\)\s*,\s*rule_desc",
        prolog_text,
        re.DOTALL,
    ):
        inner = rule_m.group(1)
        head_part = inner.split(":-", 1)[0] if ":-" in inner else inner
        head_m = re.match(r"\s*(\w+)\s*\(", head_part)
        if head_m:
            heads.add(head_m.group(1))
    return heads


def _run_pass2(
    generator: RuleGenerator,
    parsed,
    pass1_result: GeneratedRule,
    techniques: list,
    cons: Console,
) -> list[GeneratedRule]:
    """Generate follow-up rules for techniques affected by new pass-1 heads."""
    new_heads = _extract_head_predicates(pass1_result.prolog_text)
    if not new_heads:
        return []

    detector = AffectedDetector(parsed, all_techniques=techniques)
    affected_list = detector.detect(pass1_result.technique_id, new_heads)
    if not affected_list:
        return []

    pass2_rules: list[GeneratedRule] = []
    for affected in affected_list:
        cons.print(f"   Pass 2: {affected.technique_id} - {affected.detection_signal}")
        try:
            result = generator.generate_pass2_rules(
                affected,
                pass1_result.technique_id,
                new_heads,
            )
            pass2_rules.append(result)
        except Exception as exc:
            cons.print(f"     [red]Pass 2 generation failed: {exc}[/red]")

    return pass2_rules


def _build_arg_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="Generate and apply SatVAL rules from SPARTA updates."
    )
    ap.add_argument(
        "--backend",
        choices=["ollama", "claude"],
        default="ollama",
        help="LLM backend to use. Default: ollama.",
    )
    ap.add_argument(
        "--model",
        default=None,
        help="Override the backend default model.",
    )
    ap.add_argument(
        "--technique",
        default=None,
        help="Process only one SPARTA technique ID, for example EX-0020.",
    )
    ap.add_argument(
        "--diff-only",
        action="store_true",
        help="Show SPARTA/SatVAL coverage diff and stop before generation.",
    )
    ap.add_argument(
        "--force",
        action="store_true",
        help="Ignore cached SPARTA pages and fetch fresh data.",
    )
    ap.add_argument(
        "--no-review",
        action="store_true",
        help="Accept generated rules without interactive review.",
    )
    ap.add_argument(
        "--apply",
        action="store_true",
        help="Apply reviewed generated rules to the configured SatVAL rules file.",
    )
    ap.add_argument(
        "--pass2",
        action="store_true",
        help="Generate additional rules for techniques affected by pass-1 outputs.",
    )
    ap.add_argument(
        "--skip-post-apply-sync",
        action="store_true",
        help="Do not rebuild rule_index JSON or the updater chain-map workbook after --apply.",
    )
    return ap


def main() -> None:
    args = _build_arg_parser().parse_args()

    console.print("[bold]1. Parsing SatVAL rules...[/bold]")
    parser = RulesParser()
    parsed = parser.parse()
    console.print(
        f"   rules={len(parsed.rules)}, "
        f"sparta_ids={len(parsed.sparta_id_to_rules)}, "
        f"sections={len(parsed.sections)}"
    )

    console.print("[bold]2. Fetching SPARTA techniques...[/bold]")
    scraper = SpartaScraper(force=args.force)
    index_data = scraper.fetch_technique_index()
    updates = scraper.fetch_updates()
    updated_ids = {u["id"] for u in updates if u["change_type"] == "modified"}
    new_from_updates = {u["id"] for u in updates if u["change_type"] == "new"}
    console.print(
        f"   index={len(index_data)}, "
        f"new={len(new_from_updates)}, modified={len(updated_ids)}"
    )

    if args.technique:
        target_ids = [args.technique]
        console.print(f"   target={args.technique}")
    else:
        target_ids = [t["id"] for t in index_data]
        console.print(f"   targets={len(target_ids)}")

    techniques = scraper.fetch_all_techniques(
        technique_ids=target_ids,
        index_data=index_data,
    )
    console.print(f"   fetched={len(techniques)}")

    console.print("[bold]3. Computing coverage diff...[/bold]")
    differ = RuleDiffer(parsed, techniques, updated_ids, new_from_updates)
    report = differ.diff()
    differ.print_summary(report, console)

    if args.diff_only:
        current_ver = scraper.get_current_version()
        if not args.technique:
            scraper.save_version(current_ver)
            console.print(f"[dim]SPARTA version saved: {current_ver}[/dim]")
        else:
            console.print(f"[dim]SPARTA version: {current_ver}[/dim]")
        return

    actionable = report.actionable_techniques
    if not actionable:
        console.print("[green]All selected techniques are already covered.[/green]")
        return

    console.print("[bold]4. Enriching sub-technique descriptions...[/bold]")
    for item in actionable:
        tech = item.technique
        if tech.sub_techniques:
            scraper.enrich_sub_descriptions(tech)
    enriched = sum(
        1 for item in actionable
        for sub in item.technique.sub_techniques
        if sub.description
    )
    console.print(f"   enriched={enriched}")

    console.print("[bold]5. Generating rules...[/bold]")
    if args.backend == "claude":
        backend = ClaudeBackend(model=args.model) if args.model else ClaudeBackend()
    else:
        backend = OllamaBackend(model=args.model) if args.model else OllamaBackend()
    console.print(f"   backend={backend.name()}")

    generator = RuleGenerator(backend, parsed, parser, all_techniques=techniques)
    reviewer = Reviewer(console)

    filtered_actionable = []
    for item in actionable:
        if item.status == DiffStatus.MODIFIED:
            console.print(
                f"\n   [Step 0] {item.technique.id} - {item.technique.name}: "
                "checking whether an update is needed..."
            )
            assessment = generator.assess_modification_needed(
                item.technique,
                item.existing_rules,
            )
            if assessment.needs_update:
                console.print(f"   [yellow]update needed: {assessment.reason}[/yellow]")
                filtered_actionable.append(item)
            else:
                console.print(f"   [green]skip: {assessment.reason}[/green]")
        else:
            filtered_actionable.append(item)

    if not filtered_actionable:
        console.print("[green]No techniques need rule generation.[/green]")
        return

    generated_rules: list[GeneratedRule] = []
    for i, item in enumerate(filtered_actionable, 1):
        tech = item.technique
        console.print(
            f"\n   [{i}/{len(filtered_actionable)}] "
            f"{tech.id} - {tech.name} ({item.status.value})"
        )

        try:
            console.print("   Step 1: analyzing sub-techniques...")
            decisions = generator.analyze_sub_techniques(tech)
            for decision in decisions:
                label = "individual" if decision.handle_individually else "combined"
                console.print(f"     {decision.sub_id}: [{label}] {decision.reason}")

            if not args.no_review and len(decisions) > 1:
                decisions = reviewer.review_analysis(tech.id, decisions)

            console.print("   Step 2: generating SatVAL rules...")
            result = generator.generate_rules(tech, decisions)

            if result.validation_errors:
                console.print(
                    f"   [yellow]validation warnings={len(result.validation_errors)}[/yellow]"
                )
                for err in result.validation_errors:
                    console.print(f"     - {err}")
            else:
                console.print("   [green]validation passed[/green]")

            console.print("   generated rules:")
            console.print(Syntax(
                result.prolog_text,
                "prolog",
                theme="monokai",
                line_numbers=True,
            ))

            if result.new_primitives:
                console.print(f"   new primitive: {', '.join(result.new_primitives)}")
            if result.new_derived:
                console.print(f"   new derived: {', '.join(result.new_derived)}")

            generated_rules.append(result)

            if args.pass2:
                pass2_rules = _run_pass2(generator, parsed, result, techniques, console)
                if pass2_rules:
                    for p2r in pass2_rules:
                        if p2r.prolog_text.strip():
                            console.print(f"   [cyan]Pass 2 ({p2r.technique_id}):[/cyan]")
                            console.print(Syntax(
                                p2r.prolog_text,
                                "prolog",
                                theme="monokai",
                                line_numbers=True,
                            ))
                    generated_rules.extend(pass2_rules)
                    console.print(
                        f"   [cyan]Pass 2 generated {len(pass2_rules)} additional rule sets "
                        f"for affected techniques.[/cyan]"
                    )

        except Exception as exc:
            console.print(f"   [red]generation failed: {exc}[/red]")
            logger.exception("rule generation failed: %s", tech.id)

    console.print()
    console.print(f"[bold]Generation complete: {len(generated_rules)} rule sets[/bold]")
    success = sum(1 for r in generated_rules if not r.validation_errors)
    console.print(
        f"  validation passed: [green]{success}[/green], "
        f"warnings: [yellow]{len(generated_rules) - success}[/yellow]"
    )

    if not generated_rules:
        return

    if args.no_review:
        reviewed = [
            ReviewedRule(
                original=r,
                action=ReviewAction.ACCEPT,
                final_prolog=r.prolog_text,
                final_primitives=list(r.new_primitives),
                final_derived=list(r.new_derived),
                final_tabled=list(r.new_tabled),
            )
            for r in generated_rules
        ]
        console.print(f"\n[dim]auto-accepted {len(reviewed)} rule sets[/dim]")
    else:
        console.print("\n[bold]6. Reviewing generated rules...[/bold]")
        reviewed = reviewer.review_all(generated_rules)

    if reviewed and args.apply:
        console.print("\n[bold]7. Applying rules...[/bold]")
        result = reviewer.apply_rules(reviewed, parsed)
        console.print(f"  [green]backup: {result.backup_path}[/green]")
        console.print(f"  [green]inserted rules: {result.inserted_count}[/green]")
        if result.new_primitives_added:
            console.print(f"  new primitive: {', '.join(result.new_primitives_added)}")
        if result.new_derived_added:
            console.print(f"  new derived: {', '.join(result.new_derived_added)}")
        if result.new_tabled_added:
            console.print(f"  new tabled: {', '.join(result.new_tabled_added)}")
        if result.inserted_count > 0 and not args.skip_post_apply_sync:
            from . import chain_map as _chain_map_module

            console.print("\n[bold]8. Syncing derived rule artifacts...[/bold]")
            sync_result = sync_after_apply(
                rules_path=_config_module.RULES_FILE,
                rule_index_path=_config_module.RULE_INDEX_FILE,
                chain_map_path=_chain_map_module.CHAIN_MAP_FILE,
                before_parsed=parsed,
                apply_result=result,
                reviewed=reviewed,
            )
            console.print(f"  [green]rule index:[/green] {sync_result.rule_index_path}")
            if sync_result.rule_index_backup:
                console.print(f"  [dim]rule index backup: {sync_result.rule_index_backup}[/dim]")
            console.print(f"  [green]chain map:[/green] {sync_result.chain_map_path}")
            if sync_result.chain_map_backup:
                console.print(f"  [dim]chain map backup: {sync_result.chain_map_backup}[/dim]")
            console.print(f"  [green]indexed rules:[/green] {sync_result.rule_count}")
            if sync_result.warnings:
                console.print("  [yellow]conditional data review:[/yellow]")
                for warning in sync_result.warnings:
                    console.print(f"    - {warning}")
        elif result.inserted_count > 0:
            console.print("\n[yellow]Post-apply sync skipped by flag.[/yellow]")
        console.print("[bold green]Apply complete.[/bold green]")
    elif reviewed:
        console.print(
            "\n[dim]Run again with --apply to insert reviewed rules into "
            f"{_config_module.RULES_FILE.name}.[/dim]"
        )


if __name__ == "__main__":
    main()
