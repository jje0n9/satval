"""Production CLI for the SPARTA-based SatVAL rule updater."""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from rich.console import Console
from rich.syntax import Syntax

from . import config as _config_module
from .affected_detector import AffectedDetector
from .chain_map import ChainMapLoader
from .interaction import interactions
from .predicate_dict import get_all_descriptions
from .rule_summary import RuleSummaryBuilder
from .differ import RuleDiffer
from .generator import ClaudeBackend, OllamaBackend, RuleGenerator
from .models import DiffStatus, GeneratedRule, ReviewAction, ReviewedRule
from .parser import RulesParser
from .post_apply_sync import build_chain_map, build_rule_index, rule_index_entries, sync_after_apply
from .schema import declared_signatures, predicate_errors
from .reviewer import Reviewer
from .scraper import SpartaScraper
from .evidence import request_data, review_cards, rule_inventory, system_prompt
from .source_history import History, Source, from_bundle, technique_url

console = Console()
logger = logging.getLogger(__name__)


def _extract_head_predicates(prolog_text: str) -> set[str]:
    """Extract head predicate names from generated interaction_rule blocks."""
    return {r.head_name for r in interactions(prolog_text) if r.head_name}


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
    ap.add_argument("--rules", type=Path, default=_config_module.RULES_FILE,
                    help="Rules file used for parsing, context and reviewed updates.")
    context = ap.add_mutually_exclusive_group()
    context.add_argument("--check-context", action="store_true",
                         help="Validate the selected rule context locally and exit.")
    context.add_argument("--refresh-context", action="store_true",
                         help="Rebuild the local workbook and rule index from the selected .P and exit.")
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
    ap.add_argument("--source-review", action="store_true",
                    help="Track Descriptions, draft premise/conclusion evidence cards, then exit.")
    ap.add_argument("--from-diff", type=Path, help="Review the exact before/after pair in a saved step-1 report.")
    ap.add_argument("--source-bundle", type=Path, help="Use an offline SPARTA STIX bundle in review modes.")
    ap.add_argument("--previous-bundle", type=Path, help="Compare against this explicitly selected prior STIX release.")
    ap.add_argument("--review-dir", type=Path, help="Directory for source history and JSON review reports.")
    ap.add_argument("--evidence-input", type=Path, help="Validate saved evidence proposals instead of calling an LLM.")
    ap.add_argument("--review-assumptions", type=Path, help="Optional JSON object of named case assumptions.")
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


def _backend(args):
    backend_class = ClaudeBackend if args.backend == "claude" else OllamaBackend
    return backend_class(model=args.model) if args.model else backend_class()


def _evidence_stage(args, history, report, inventory):
    inputs = None
    assumptions = {}
    if args.review_assumptions:
        assumptions = json.loads(args.review_assumptions.read_text(encoding="utf-8-sig"))
        if not isinstance(assumptions, dict) or not all(isinstance(v, str) for v in assumptions.values()):
            raise ValueError("Expected a JSON mapping from assumption IDs to source text")
    if args.evidence_input:
        inputs = json.loads(args.evidence_input.read_text(encoding="utf-8-sig"))
        if inputs.get("rules_sha256") != report["rules_sha256"]:
            raise ValueError("Evidence input belongs to a different rule revision")
    report["assumptions"] = assumptions
    report["stage"] = "evidence_in_progress"
    report["review_started_at"] = datetime.now(timezone.utc).isoformat()
    prompt = system_prompt() if inputs is None else None
    if prompt is not None:
        report["review_prompt_sha256"] = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
    incomplete = False
    backend = None
    for tid, item in report["techniques"].items():
        if item["status"] == "unchanged" and not args.technique and item["compared_with"] == "specified_bundle":
            item["evidence_review"] = {"status": "unchanged", "cards": []}
            continue
        if item["status"] in ("retired", "unavailable"):
            item["evidence_review"] = {"status": item["status"], "cards": []}
            incomplete |= item["status"] == "unavailable"
            continue
        data = request_data(item, inventory.get(tid, {}), assumptions)
        error = None
        try:
            if inputs is None:
                if backend is None:
                    backend = _backend(args)
                raw = backend.generate(prompt, json.dumps(data, ensure_ascii=False))
                raw = raw.strip()
                if raw.startswith("```json") and raw.endswith("```"):
                    raw = raw[7:-3]
                proposal = json.loads(raw)
            else:
                proposal = inputs["techniques"][tid]
                if proposal["snapshot"] != item["current"]["snapshot"]:
                    raise ValueError("Evidence input belongs to a different Description snapshot")
                if "previous_snapshot" in proposal and proposal["previous_snapshot"] != (item["previous"] or {}).get("snapshot"):
                    raise ValueError("Evidence input specifies a different prior snapshot")
            review = review_cards(data, proposal)
        except Exception as exc:
            # Keep per-technique failures visible even for provider-specific errors.
            error = f"{type(exc).__name__}: {exc}" if inputs is not None else type(exc).__name__
            review = review_cards(data, None)
        if error:
            review["errors"].insert(0, error)
        review["author"] = "imported" if inputs is not None else (backend.name() if backend else args.backend)
        item["evidence_review"] = review
        incomplete |= review["status"] == "incomplete"
        history.write_report(report)
    report["stage"] = "evidence_incomplete" if incomplete else "evidence_review"
    return incomplete


def _finish_evidence(args, history, report, inventory):
    incomplete = _evidence_stage(args, history, report, inventory)
    path = history.write_report(report)
    history.record_citations(report)
    console.print(f"   Evidence review: {path}", markup=False)
    if incomplete:
        raise SystemExit(2)


def main() -> None:
    cli = _build_arg_parser()
    args = cli.parse_args()
    if (args.source_review or args.diff_only) and (args.apply or args.refresh_context or args.check_context):
        cli.error("Source review and diff modes cannot be combined with apply or context operations")
    if args.source_review and args.diff_only:
        cli.error("Choose --diff-only or --source-review")
    if args.source_bundle and not (args.source_review or args.diff_only):
        cli.error("--source-bundle requires --source-review or --diff-only")
    if args.previous_bundle and not args.source_bundle:
        cli.error("--previous-bundle requires --source-bundle")
    if (args.evidence_input or args.review_assumptions) and not args.source_review:
        cli.error("Evidence inputs require --source-review")
    if args.from_diff and (not args.source_review or args.source_bundle or args.previous_bundle or args.force):
        cli.error("--from-diff needs --source-review and uses the source pair already on disk")

    console.print("[bold]1. Parsing SatVAL rules...[/bold]")
    parser = RulesParser(args.rules.resolve())
    parsed = parser.parse()
    console.print(
        f"   rules={len(parsed.rules)}, "
        f"sparta_ids={len(parsed.sparta_id_to_rules)}, "
        f"sections={len(parsed.sections)}"
    )
    if parsed.is_v2 and (args.check_context or args.refresh_context):
        primitives, derived = declared_signatures(parsed)
        tabled = {f"{name}/{arity}" for name, arity in parsed.tabled}
        errors = predicate_errors(parsed.raw_text, primitives, derived, tabled)
        if errors:
            raise ValueError("Invalid source predicate signatures:\n" + "\n".join(errors))
    if args.refresh_context:
        index = _config_module.index_path_for(parser.path)
        chain_path = _config_module.chain_path_for(parser.path)
        build_chain_map(parser.path, chain_path)
        build_rule_index(parser.path, index, parsed)
    if args.check_context or args.refresh_context:
        chain = ChainMapLoader(parsed)
        count = chain.rule_count()
        summaries = RuleSummaryBuilder(parsed).build_all()
        console.print(f"   source={parser.path}", markup=False)
        console.print(f"   chain={chain.path if chain.path and chain.path.exists() else 'derived from source in memory'}",
                      markup=False)
        console.print(f"   chain_rows={count}, technique_summaries={len(summaries)}, "
                      f"predicate_signatures={len(get_all_descriptions(parsed))}")
        index_path = _config_module.index_path_for(parser.path)
        if index_path.exists():
            index = json.loads(index_path.read_text(encoding="utf-8-sig"))
            digest = hashlib.sha256(parser.path.read_bytes()).hexdigest()
            entries = index.get("rules", [])
            if (index.get("metadata", {}).get("source_sha256") != digest or len(entries) != count
                    or (parsed.is_v2 and entries != rule_index_entries(parsed))):
                raise ValueError(f"Rule index does not match the selected rules: {index_path}")
            console.print(f"   rule_index={index_path} ({count} entries)", markup=False)
        else:
            console.print(f"   rule_index={index_path} (not built)", markup=False)
        if args.technique:
            matches = RuleSummaryBuilder(parsed).build_for_ids([args.technique])
            console.print(f"   {args.technique}: matching_rule_summaries={len(matches)}", markup=False)
        console.print(f"   pass2_eligible_heads={len(AffectedDetector.eligible_heads(parsed))}")
        return

    if args.from_diff:
        report = json.loads(args.from_diff.read_text(encoding="utf-8-sig"))
        rules_hash = hashlib.sha256(parser.path.read_bytes()).hexdigest()
        if (report.get("schema_version") != 1 or report.get("stage") != "source_diff" or
                report.get("rules_sha256") != rules_hash or Path(report["rules"]).resolve() != parser.path):
            cli.error("Select a step-1 report for this exact rules file and revision")
        if args.technique:
            if args.technique not in report["techniques"]:
                cli.error("--technique is absent from this diff")
            report["techniques"] = {args.technique: report["techniques"][args.technique]}
        report["source_run"] = report["run"]
        report["run"] = uuid4().hex
        history = History(args.review_dir or args.from_diff.parent, parser.path)
        _finish_evidence(args, history, report, rule_inventory(parsed))
        return

    console.print("[bold]2. Reading SPARTA techniques...[/bold]")
    if args.source_bundle:
        release, pages = from_bundle(args.source_bundle)
        comparison = from_bundle(args.previous_bundle) if args.previous_bundle else None
        if comparison:
            older = comparison[0].lower().removeprefix("v")
            newer = release.lower().removeprefix("v")
            if all(v.replace(".", "").isdigit() for v in (older, newer)):
                if tuple(map(int, older.split("."))) >= tuple(map(int, newer.split("."))):
                    cli.error("--previous-bundle must be an earlier release")
        target_ids = [args.technique] if args.technique else sorted(set(pages) | (set(comparison[1]) if comparison else set()))
        updates = []
    else:
        scraper = SpartaScraper(force=args.force, version_file=_config_module.version_path_for(parser.path))
        updates = scraper.fetch_updates()
        release = scraper.get_current_version()
        scraper.cache_release = release
        index_data = [] if args.technique else scraper.fetch_technique_index()
        target_ids = [args.technique] if args.technique else [t["id"] for t in index_data]
        if not target_ids:
            raise ValueError("Empty SPARTA index: no reliable source observation available")
        techniques = scraper.fetch_all_techniques(technique_ids=target_ids, index_data=index_data)
        if args.source_review or args.diff_only or parsed.is_v2:
            # Observe sub-techniques at their own URLs, including release notices
            # for pages absent from the index. Preserve the original generation target list.
            children = {s.id for t in techniques for s in t.sub_techniques}
            if not args.technique:
                children.update(u["id"] for u in updates)
            extra = sorted(children - set(target_ids))
            target_ids = target_ids + extra
            extra_pages = scraper.fetch_all_techniques(technique_ids=extra, index_data=[]) if extra else []
            pages = {t.id: Source(t.id, t.name, t.description, release, technique_url(t.id), "web",
                                  t.last_modified, "deprecated" in t.name.lower())
                     for t in [*techniques, *extra_pages]}
            for tech in techniques:
                for child in tech.sub_techniques:
                    if child.id in pages:
                        child.description = pages[child.id].description
    notices = {u["id"]: u["change_type"] for u in updates}
    if args.source_review or args.diff_only or parsed.is_v2:
        history = History(args.review_dir or _config_module.BASE_DIR / "workspace_data" /
                          "sparta_updater" / parser.path.stem, parser.path)
        inventory = rule_inventory(parsed)
        rules_digest = hashlib.sha256(parser.path.read_bytes()).hexdigest()
        source_report = history.observe(target_ids, pages, release, notices,
                                        {tid: list(rules) for tid, rules in inventory.items()}, rules_digest,
                                        comparison if args.source_bundle else None)
        source_report["stage"] = "source_diff"
        if args.source_bundle:
            source_report["source_bundle"] = str(args.source_bundle.resolve())
        if args.previous_bundle:
            source_report["previous_bundle"] = str(args.previous_bundle.resolve())
            source_report["previous_release"] = comparison[0]
        path = history.write_report(source_report)
        console.print(f"   Source review: {path}", markup=False)
        if args.source_review:
            _finish_evidence(args, history, source_report, inventory)
            return
        if args.source_bundle:
            if any(item["status"] == "unavailable" for item in source_report["techniques"].values()):
                raise SystemExit(2)
            return
    updated_ids = {u["id"] for u in updates if u["change_type"] == "modified"}
    new_from_updates = {u["id"] for u in updates if u["change_type"] == "new"}
    console.print(f"   fetched={len(techniques)}")

    console.print("[bold]3. Computing coverage diff...[/bold]")
    differ = RuleDiffer(parsed, techniques, updated_ids, new_from_updates)
    report = differ.diff()
    differ.print_summary(report, console)

    if args.diff_only:
        if any(item["status"] == "unavailable" for item in source_report["techniques"].values()):
            raise SystemExit(2)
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
    backend = _backend(args)
    console.print(f"   backend={backend.name()}")

    generator = RuleGenerator(backend, parsed, parser, all_techniques=techniques)
    generator.chain_map_loader.rule_count()
    if args.pass2 and not AffectedDetector.eligible_heads(parsed):
        console.print("   Pass 2 has no eligible predicates in the selected rules.")
    reviewer = Reviewer(console, rules_path=parser.path)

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
        index_path = _config_module.index_path_for(parser.path)
        chain_path = _config_module.chain_path_for(parser.path)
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
            console.print("\n[bold]8. Syncing derived rule artifacts...[/bold]")
            sync_result = sync_after_apply(
                rules_path=parser.path,
                rule_index_path=index_path,
                chain_map_path=chain_path,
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
        if parsed.is_v2 and result.inserted_count:
            after = rule_inventory(parser.parse())
            added = {tid: sorted(set(rules) - set(inventory.get(tid, {}))) for tid, rules in after.items()}
            history.record_applications(source_report, added, hashlib.sha256(parser.path.read_bytes()).hexdigest())
        console.print("[bold green]Apply complete.[/bold green]")
    elif reviewed:
        console.print(
            "\n[dim]Run again with --apply to insert reviewed rules into "
            f"{parser.path.name}.[/dim]"
        )


if __name__ == "__main__":
    main()
