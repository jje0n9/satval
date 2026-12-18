"""Compare parsed SatVAL rules with SPARTA techniques."""

from collections import defaultdict

from rich.console import Console
from rich.table import Table

from .config import is_excluded
from .models import (
    DiffItem, DiffReport, DiffStatus, ParsedRulesFile, Technique,
)


class RuleDiffer:
    """Build coverage and update reports for SPARTA techniques."""

    def __init__(self, parsed_rules: ParsedRulesFile,
                 techniques: list[Technique],
                 updated_ids: set[str] | None = None,
                 new_from_updates_ids: set[str] | None = None):
        self.parsed = parsed_rules
        self.techniques = techniques
        self.updated_ids = updated_ids or set()
        self.new_from_updates_ids = new_from_updates_ids or set()

    def diff(self) -> DiffReport:
        """Return a categorized diff report."""
        new_items: list[DiffItem] = []
        modified_items: list[DiffItem] = []
        covered_items: list[DiffItem] = []
        excluded_items: list[DiffItem] = []

        for tech in self.techniques:
            item = self._classify_technique(tech)
            if item.status == DiffStatus.NEW:
                new_items.append(item)
            elif item.status == DiffStatus.MODIFIED:
                modified_items.append(item)
            elif item.status == DiffStatus.COVERED:
                covered_items.append(item)
            elif item.status == DiffStatus.EXCLUDED:
                excluded_items.append(item)

        all_items = new_items + modified_items + covered_items + excluded_items
        coverage = self._compute_coverage_stats(all_items)

        return DiffReport(
            new_techniques=new_items,
            modified_techniques=modified_items,
            covered_techniques=covered_items,
            excluded_techniques=excluded_items,
            coverage_by_tactic=coverage,
        )

    def _classify_technique(self, tech: Technique) -> DiffItem:
        """Classify one technique as covered, new, modified, or excluded."""
        if is_excluded(tech.id):
            present = [r for sid, rules in self.parsed.sparta_id_to_rules.items()
                       if sid == tech.id or sid.startswith(tech.id + ".") for r in rules]
            return DiffItem(
                technique=tech,
                status=DiffStatus.COVERED if present else DiffStatus.EXCLUDED,
                existing_rules=present,
                reason=(f"{len(present)} reviewed rule(s); excluded from automatic updates"
                        if present else "excluded from automatic updates"),
            )

        existing_rules = list(self.parsed.sparta_id_to_rules.get(tech.id, []))
        covered_subs: list[str] = []
        missing_subs: list[str] = []

        seen_sub_ids: set[str] = set()
        for sub in tech.sub_techniques:
            if sub.id in seen_sub_ids:
                continue
            seen_sub_ids.add(sub.id)
            sub_rules = self.parsed.sparta_id_to_rules.get(sub.id, [])
            if sub_rules:
                existing_rules.extend(sub_rules)
                covered_subs.append(sub.id)
            elif not is_excluded(sub.id):
                missing_subs.append(sub.id)

        has_rules = len(existing_rules) > 0

        if has_rules:
            is_updated = (
                tech.id in self.updated_ids
                or any(sub.id in self.updated_ids
                       for sub in tech.sub_techniques
                       if not is_excluded(sub.id))
            )
            if is_updated:
                reason = f"SPARTA update detected ({len(existing_rules)} existing rule(s))"
                if missing_subs:
                    reason += f", missing sub-techniques: {', '.join(missing_subs)}"
                return DiffItem(
                    technique=tech,
                    status=DiffStatus.MODIFIED,
                    existing_rules=existing_rules,
                    reason=reason,
                    missing_subs=missing_subs,
                )
            reason = f"{len(existing_rules)} existing rule(s)"
            if missing_subs:
                reason += f", missing sub-techniques: {', '.join(missing_subs)}"
            return DiffItem(
                technique=tech,
                status=DiffStatus.COVERED,
                existing_rules=existing_rules,
                reason=reason,
                missing_subs=missing_subs,
            )
        else:
            is_announced = (
                tech.id in self.new_from_updates_ids
                or any(sub.id in self.new_from_updates_ids
                       for sub in tech.sub_techniques)
            )
            reason = "no existing rule"
            if is_announced:
                reason = "new in SPARTA updates, " + reason
            if tech.sub_techniques:
                sub_count = len([s for s in tech.sub_techniques if not is_excluded(s.id)])
                reason += f" (sub-technique {sub_count})"
            return DiffItem(
                technique=tech,
                status=DiffStatus.NEW,
                existing_rules=[],
                reason=reason,
            )

    def _compute_coverage_stats(self, items: list[DiffItem]) -> dict[str, dict[str, int]]:
        """Aggregate status counts by tactic."""
        stats: dict[str, dict[str, int]] = defaultdict(
            lambda: {"covered": 0, "new": 0, "modified": 0, "excluded": 0, "total": 0}
        )
        for item in items:
            tactic_key = item.technique.tactic.value
            stats[tactic_key][item.status.value] += 1
            stats[tactic_key]["total"] += 1
        return dict(stats)

    def print_summary(self, report: DiffReport, console: Console | None = None) -> None:
        """Print a terminal summary of the diff report."""
        console = console or Console()

        console.print()
        console.print("[bold]SPARTA coverage analysis[/bold]")
        console.print(
            f"  COVERED: [green]{len(report.covered_techniques)}[/green]  "
            f"NEW: [red]{len(report.new_techniques)}[/red]  "
            f"MODIFIED: [yellow]{len(report.modified_techniques)}[/yellow]  "
            f"EXCLUDED: [dim]{len(report.excluded_techniques)}[/dim]"
        )
        console.print()

        tactic_table = Table(title="Coverage by tactic")
        tactic_table.add_column("Tactic", style="bold")
        tactic_table.add_column("Covered", style="green", justify="right")
        tactic_table.add_column("New", style="red", justify="right")
        tactic_table.add_column("Modified", style="yellow", justify="right")
        tactic_table.add_column("Excluded", style="dim", justify="right")
        tactic_table.add_column("Total", justify="right")

        tactic_order = ["REC", "RD", "IA", "EX", "PER", "DE", "LM", "EXF", "IMP"]
        for tac in tactic_order:
            if tac in report.coverage_by_tactic:
                s = report.coverage_by_tactic[tac]
                tactic_table.add_row(
                    tac,
                    str(s["covered"]), str(s["new"]),
                    str(s["modified"]), str(s["excluded"]),
                    str(s["total"]),
                )
        console.print(tactic_table)

        if report.new_techniques:
            console.print()
            new_table = Table(title="[red]New techniques requiring rules[/red]")
            new_table.add_column("ID", style="bold")
            new_table.add_column("Name")
            new_table.add_column("Tactic")
            new_table.add_column("Notes")
            for item in sorted(report.new_techniques, key=lambda x: x.technique.id):
                new_table.add_row(
                    item.technique.id,
                    item.technique.name,
                    item.technique.tactic.value,
                    item.reason,
                )
            console.print(new_table)

        if report.modified_techniques:
            console.print()
            mod_table = Table(title="[yellow]Modified techniques requiring review[/yellow]")
            mod_table.add_column("ID", style="bold")
            mod_table.add_column("Name")
            mod_table.add_column("Notes")
            for item in sorted(report.modified_techniques, key=lambda x: x.technique.id):
                mod_table.add_row(
                    item.technique.id,
                    item.technique.name,
                    item.reason,
                )
            console.print(mod_table)

        partial = [i for i in report.covered_techniques if i.missing_subs]
        if partial:
            console.print()
            par_table = Table(
                title="[cyan]Partially covered techniques[/cyan]"
            )
            par_table.add_column("ID", style="bold")
            par_table.add_column("Name")
            par_table.add_column("Existing rules", justify="right")
            par_table.add_column("Missing sub-techniques")
            for item in sorted(partial, key=lambda x: x.technique.id):
                par_table.add_row(
                    item.technique.id,
                    item.technique.name,
                    str(len(item.existing_rules)),
                    ", ".join(item.missing_subs),
                )
            console.print(par_table)

        actionable = report.actionable_techniques
        if actionable:
            console.print()
            console.print(
                f"[bold]Generation target: {len(actionable)} technique(s)[/bold] "
                f"(NEW {len(report.new_techniques)} + "
                f"MODIFIED {len(report.modified_techniques)} + "
                f"PARTIAL {len(partial)})"
            )

        console.print()
