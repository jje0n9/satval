"""Load attack-chain context from the SatVAL rule chain map."""

import logging
import os
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

_DEFAULT_CHAIN_MAP = Path(__file__).resolve().parent / "satval_tactic_chain_map.xlsx"
CHAIN_MAP_FILE = Path(os.environ.get("SATVAL_CHAIN_MAP_FILE", str(_DEFAULT_CHAIN_MAP)))


def _all_codes_tokens(all_codes: str) -> set[str]:
    """Split an AllCodes cell into exact SPARTA code tokens."""
    return {t.strip() for t in all_codes.replace(";", ",").split(",") if t.strip()}


class ChainMapLoader:
    """Extract upstream and downstream rule context for one technique."""

    def __init__(self):
        self._rows: list[dict] = []
        self._loaded = False

    def _load(self) -> None:
        """Load the workbook once."""
        if self._loaded:
            return
        if not CHAIN_MAP_FILE.exists():
            logger.warning("Chain map file not found: %s", CHAIN_MAP_FILE)
            self._loaded = True
            return

        try:
            import openpyxl
        except ImportError:
            logger.warning("openpyxl is not installed; chain map support is disabled")
            self._loaded = True
            return

        wb = openpyxl.load_workbook(CHAIN_MAP_FILE, read_only=True, data_only=True)
        ws = wb["Rule_Chain_Map"]

        headers = [cell.value for cell in next(ws.iter_rows(max_row=1))]
        for row in ws.iter_rows(min_row=2, values_only=True):
            d = {}
            for i, h in enumerate(headers):
                if h and i < len(row):
                    d[h] = str(row[i]).strip() if row[i] else ""
            if d.get("RuleID"):
                self._rows.append(d)

        wb.close()
        self._loaded = True
        logger.info("Loaded chain map with %d rules", len(self._rows))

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
            if tc.startswith(target_prefix) or target_prefix in _all_codes_tokens(all_codes):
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

        target_head_sigs: set[str] = set()
        target_head_names: set[str] = set()
        for row in self._rows:
            if row["RuleID"] in target_rule_ids:
                hs = row.get("HeadSig", "")
                if hs:
                    target_head_sigs.add(hs)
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
                        if not c.strip().startswith(target_prefix)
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
                            is_target_head = any(
                                pred_sig in ths for ths in target_head_sigs
                            )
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
            if tc.startswith(target_prefix) or target_prefix in _all_codes_tokens(all_codes):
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
            if tc.startswith(target_prefix) or target_prefix in _all_codes_tokens(all_codes):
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
