"""Build compact summaries of existing SatVAL rules."""

from .models import ExistingRule, ParsedRulesFile, RuleSummary


class RuleSummaryBuilder:
    """Convert parsed rules into one-line prompt summaries."""

    def __init__(self, parsed: ParsedRulesFile):
        self.parsed = parsed

    def build_all(self) -> list[RuleSummary]:
        """Summarize all rules with SPARTA ids."""
        return [self._summarize_rule(r) for r in self.parsed.rules if r.sparta_id]

    def build_for_ids(self, technique_ids: list[str]) -> list[RuleSummary]:
        """Summarize rules matching the requested technique ids."""
        summaries: list[RuleSummary] = []
        for rule in self.parsed.rules:
            if not rule.sparta_id:
                continue
            for tid in technique_ids:
                if rule.sparta_id == tid or rule.sparta_id.startswith(tid + "."):
                    summaries.append(self._summarize_rule(rule))
                    break
        return summaries

    def format_summary_text(self, summaries: list[RuleSummary]) -> str:
        """Format summaries as prompt text."""
        if not summaries:
            return "(no rules to summarize)"
        lines: list[str] = []
        for s in summaries:
            body = ", ".join(s.body_predicates)
            lines.append(f"{s.sparta_id}: {s.head} <- {body}  [{s.description}]")
        return "\n".join(lines)

    def _summarize_rule(self, rule: ExistingRule) -> RuleSummary:
        """Summarize one parsed rule."""
        args_str = ", ".join(rule.head_args)
        head = f"{rule.head_predicate}({args_str})"
        return RuleSummary(
            sparta_id=rule.sparta_id or "",
            head=head,
            body_predicates=list(rule.body_predicates),
            description=rule.rule_desc_text,
        )
