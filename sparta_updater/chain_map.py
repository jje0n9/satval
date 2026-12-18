"""Load attack-chain context from the SatVAL rule chain map."""

import logging
import os
import hashlib
from pathlib import Path
from typing import Optional
from . import config
from .models import ParsedRulesFile

logger = logging.getLogger(__name__)

CHAIN_MAP_FILE = Path(os.environ.get("SATVAL_CHAIN_MAP_FILE", config._default_chain_path(config.RULES_FILE)))


def _all_codes_tokens(all_codes: str) -> set[str]:
    """Split an AllCodes cell into exact SPARTA code tokens."""
    return {t.strip() for t in all_codes.replace(";", ",").split(",") if t.strip()}


class ChainMapLoader:
    """Extract upstream and downstream rule context for one technique."""

    def __init__(self, parsed: ParsedRulesFile | None = None, path: Path | None = None):
        if parsed is None and path is None:
            from .parser import RulesParser
            path = CHAIN_MAP_FILE
            if path == config.chain_path_for(config.RULES_FILE):
                parsed = RulesParser().parse()
        self.explicit_path = path is not None or "SATVAL_CHAIN_MAP_FILE" in os.environ
        self.parsed = parsed
        self.path = path
        if self.path is None and parsed is not None and parsed.source_path:
            self.path = config.chain_path_for(parsed.source_path)
        self._rows: list[dict] = []
        self._loaded = False

    def _load(self) -> None:
        """Load the workbook once."""
        if self._loaded:
            return
        from .chain_map_builder import HEADERS, rows_for

        if self.path is None or not self.path.exists():
            if self.path is not None and self.explicit_path:
                raise FileNotFoundError(self.path)
            if self.parsed is not None:
                self._rows = rows_for(self.parsed)
            elif self.path is not None:
                logger.warning("Chain map file not found: %s", self.path)
            self._loaded = True
            return

        import openpyxl
        wb = openpyxl.load_workbook(self.path, read_only=True, data_only=True)
        try:
            values = iter(wb["Rule_Chain_Map"].values)
            headers = next(values, ())
            if not set(HEADERS).issubset(headers):
                raise ValueError(f"Missing Rule_Chain_Map columns in {self.path}")
            rows = []
            for values_row in values:
                row = {k: str(v).strip() if v is not None else "" for k,v in zip(headers, values_row)}
                if row.get("RuleID"):
                    rows.append({k:row.get(k, "") for k in HEADERS})
            if self.parsed is not None and "Rule_Descriptions" in wb.sheetnames:
                desc = wb["Rule_Descriptions"]
                if self.parsed.source_path is not None:
                    digest = hashlib.sha256(self.parsed.source_path.read_bytes()).hexdigest()
                    if digest not in str(desc["B5"].value):
                        raise ValueError(f"Description sheet source hash differs: {self.path}")
                actual = desc.iter_rows(min_row=10, min_col=2, max_col=8, values_only=True)
                expected = [(r["RuleID"], rule.sparta_id or "HELPER", rule.rule_desc_text,
                             r["BodyAtoms"].replace("; ", "\n"), r["Head"], rule.confidence, rule.line_start)
                            for r, rule in zip(rows, self.parsed.rules)]
                if list(actual) != expected:
                    raise ValueError(f"Description sheet does not match the selected rules: {self.path}")
        finally:
            wb.close()
        if self.parsed is not None:
            expected = rows_for(self.parsed)
            if self.parsed.source_path == config.LEGACY_RULES and len(rows) == len(expected):
                # The legacy exporter serialized multiline calls with arity zero.
                # Accept that spelling only for the matching source atom.
                for row, source in zip(rows, expected):
                    atoms = source["BodyAtoms"].split("; ")
                    sigs = source["BodySignatures"].split(", ")
                    old = ", ".join(sig.split("/")[0] + "/0" if "\n" in atom else sig
                                    for atom, sig in zip(atoms, sigs))
                    if row["BodySignatures"] == old:
                        row["BodySignatures"] = source["BodySignatures"]
            if rows != expected:
                raise ValueError(f"Chain workbook does not match the selected rules: {self.path}")
        self._rows = rows
        self._loaded = True
        logger.info("Loaded chain map with %d rules", len(self._rows))

    def rule_count(self) -> int:
        self._load()
        return len(self._rows)

    def records(self) -> list[dict[str, str]]:
        """Return an independent copy of the validated workbook records."""
        self._load()
        return [row.copy() for row in self._rows]

    def get_neighbor_chain(
        self,
        technique_id: str,
        max_lines: int = 40,
        excluded_predicates: Optional[set[str]] = None,
        parsed_heads: Optional[set[str]] = None,
    ) -> str:
        """Return upstream/downstream rule context for an LLM prompt."""
        self._load()
        if not self._rows:
            return ""

        target_prefix = technique_id.replace(".", "-")

        target_rule_ids: set[str] = set()
        for row in self._rows:
            tc = row.get("TechniqueCode", "")
            all_codes = row.get("AllCodes", "")
            if tc == target_prefix or tc.startswith(target_prefix + "-") or target_prefix in _all_codes_tokens(all_codes):
                target_rule_ids.add(row["RuleID"])

        if not target_rule_ids:
            return ""

        upstream_ids: set[str] = set()
        downstream_ids: set[str] = set()
        for row in self._rows:
            if row["RuleID"] not in target_rule_ids:
                continue
            for rid in row.get("PrereqRuleIDs", "").split(", "):
                rid = rid.strip()
                if rid and rid not in target_rule_ids:
                    upstream_ids.add(rid)
            for rid in row.get("ChainsToRuleIDs", "").split(", "):
                rid = rid.strip()
                if rid and rid not in target_rule_ids:
                    downstream_ids.add(rid)

        id_to_row = {row["RuleID"]: row for row in self._rows}

        target_head_names: set[str] = set()
        for row in self._rows:
            if row["RuleID"] in target_rule_ids:
                hs = row.get("HeadSig", "")
                if hs:
                    target_head_names.add(hs.split("/")[0])
        if excluded_predicates:
            target_head_names.update(excluded_predicates)
        if parsed_heads is not None:
            all_xlsx_heads = set()
            for row in self._rows:
                hs = row.get("HeadSig", "")
                if hs:
                    all_xlsx_heads.add(hs.split("/")[0])
            missing_from_parsed = all_xlsx_heads - parsed_heads
            target_head_names.update(missing_from_parsed)

        lines: list[str] = []
        lines.append(
            f"Attack chain context for {technique_id} "
            f"(rules of {technique_id} itself are excluded):"
        )
        lines.append("")

        if upstream_ids:
            lines.append("### Upstream (precondition providers for this technique):")
            count = 0
            for rid in sorted(upstream_ids):
                if count >= max_lines // 2:
                    break
                row = id_to_row.get(rid)
                if not row:
                    continue
                head = row.get("HeadSig", "->")
                head_name = head.split("/")[0] if "/" in head else head
                if head_name in target_head_names:
                    continue
                tc = row.get("TechniqueCode", "->")
                desc = row.get("Description", "")[:100]
                body_sigs = row.get("BodySignatures", "")
                chains_to = row.get("ChainsToTechniqueCodes", "")
                if chains_to:
                    filtered = [
                        c.strip() for c in chains_to.split(",")
                        if c.strip() != target_prefix and not c.strip().startswith(target_prefix + "-")
                    ]
                    chains_to = ", ".join(filtered) if filtered else ""
                lines.append(
                    f"  {rid} [{tc}]: {head} - {desc}"
                )
                lines.append(
                    f"    body: {body_sigs}"
                )
                if chains_to:
                    lines.append(
                        f"    also feeds into: {chains_to}"
                    )
                count += 1

        if downstream_ids:
            lines.append("")
            lines.append("### Downstream (rules that consume this technique's outputs):")
            count = 0
            for rid in sorted(downstream_ids):
                if count >= max_lines // 2:
                    break
                row = id_to_row.get(rid)
                if not row:
                    continue
                tc = row.get("TechniqueCode", "->")
                head = row.get("HeadSig", "->")
                head_name = head.split("/")[0] if "/" in head else head
                desc = row.get("Description", "")[:100]
                if head_name in target_head_names:
                    continue
                prereq_raw = row.get("ChainingPrereqAtoms", "")
                if prereq_raw:
                    prereq_parts = []
                    for part in prereq_raw.split("; "):
                        part = part.strip()
                        if "<=" in part:
                            pred_part, source_part = part.split("<=", 1)
                            pred_part = pred_part.strip()
                            sources = [
                                s.strip() for s in source_part.split(",")
                                if s.strip() not in target_rule_ids
                            ]
                            pred_sig = pred_part.split("(")[0].strip() if "(" in pred_part else pred_part
                            is_target_head = pred_sig in target_head_names
                            if sources:
                                prereq_parts.append(
                                    f"{pred_part} <= {', '.join(sources)}"
                                )
                            elif is_target_head:
                                prereq_parts.append(
                                    f"<{technique_id}_output> (this technique should produce a matching predicate here)"
                                )
                            else:
                                prereq_parts.append(pred_part)
                        else:
                            prereq_parts.append(part)
                    prereq = "; ".join(prereq_parts)
                else:
                    prereq = ""

                lines.append(
                    f"  {rid} [{tc}]: {head} - {desc}"
                )
                if prereq:
                    lines.append(
                        f"    needs: {prereq}"
                    )
                count += 1

        return "\n".join(lines)

    def get_upstream_head_predicates(
        self,
        technique_id: str,
        parsed_heads: set[str] | None = None,
    ) -> set[str]:
        """Return head predicate names of upstream rules."""
        self._load()
        if not self._rows:
            return set()

        target_prefix = technique_id.replace(".", "-")

        target_rule_ids: set[str] = set()
        target_head_names: set[str] = set()
        for row in self._rows:
            tc = row.get("TechniqueCode", "")
            all_codes = row.get("AllCodes", "")
            if tc == target_prefix or tc.startswith(target_prefix + "-") or target_prefix in _all_codes_tokens(all_codes):
                target_rule_ids.add(row["RuleID"])
                hs = row.get("HeadSig", "")
                if hs:
                    target_head_names.add(hs.split("/")[0])

        upstream_ids: set[str] = set()
        for row in self._rows:
            if row["RuleID"] not in target_rule_ids:
                continue
            for rid in row.get("PrereqRuleIDs", "").split(", "):
                rid = rid.strip()
                if rid and rid not in target_rule_ids:
                    upstream_ids.add(rid)

        result: set[str] = set()
        for row in self._rows:
            if row["RuleID"] in upstream_ids:
                hs = row.get("HeadSig", "")
                if hs:
                    name = hs.split("/")[0]
                    if name not in target_head_names:
                        result.add(name)

        if parsed_heads is not None:
            result &= parsed_heads

        return result

    def get_downstream_body_predicates(
        self,
        technique_id: str,
        parsed_heads: set[str] | None = None,
    ) -> set[str]:
        """Return body predicate names used by downstream rules."""
        self._load()
        if not self._rows:
            return set()

        target_prefix = technique_id.replace(".", "-")

        target_rule_ids: set[str] = set()
        target_head_names: set[str] = set()
        for row in self._rows:
            tc = row.get("TechniqueCode", "")
            all_codes = row.get("AllCodes", "")
            if tc == target_prefix or tc.startswith(target_prefix + "-") or target_prefix in _all_codes_tokens(all_codes):
                target_rule_ids.add(row["RuleID"])
                hs = row.get("HeadSig", "")
                if hs:
                    target_head_names.add(hs.split("/")[0])

        downstream_ids: set[str] = set()
        for row in self._rows:
            if row["RuleID"] not in target_rule_ids:
                continue
            for rid in row.get("ChainsToRuleIDs", "").split(", "):
                rid = rid.strip()
                if rid and rid not in target_rule_ids:
                    downstream_ids.add(rid)

        result: set[str] = set()
        for row in self._rows:
            if row["RuleID"] in downstream_ids:
                atoms = row.get("ChainingPrereqAtoms", "")
                for atom in atoms.split(";"):
                    atom = atom.strip()
                    if "<=" in atom:
                        pred_part = atom.split("<=")[0].strip()
                        # pred_part: "predName(args)" or "predName/arity"
                        name = pred_part.split("(")[0].split("/")[0].strip()
                        if name and name not in target_head_names:
                            result.add(name)

        if parsed_heads is not None:
            result &= parsed_heads

        return result
