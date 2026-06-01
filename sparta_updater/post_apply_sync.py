"""Post-apply synchronization for generated SatVAL rules.

After the updater inserts rules into SatVAL_rules.P, two derived artifacts
must stay in lockstep:

* rule_index_SatVAL_rules.json for satval_input_generator demand slicing.
* sparta_updater/satval_tactic_chain_map.xlsx for updater chain context.

The risk-assessment CSV files need human choices, so this module reports likely
follow-up work instead of mutating them.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import shutil
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Iterable, Optional

from .models import ApplyResult, ParsedRulesFile, ReviewedRule
from .parser import RulesParser


LINK_DEMAND_PREDICATES = (
    "gsUplinkOverlapOpportunity",
    "linkCapable",
    "linkPrecedes",
    "temporalCrosslinkStep",
    "orbitalContact",
)


@dataclass
class PostApplySyncResult:
    rule_index_path: Path
    chain_map_path: Path
    rule_index_backup: Optional[Path] = None
    chain_map_backup: Optional[Path] = None
    rule_count: int = 0
    warnings: list[str] = field(default_factory=list)


def sync_after_apply(
    *,
    rules_path: Path,
    rule_index_path: Path,
    chain_map_path: Path,
    before_parsed: ParsedRulesFile,
    apply_result: ApplyResult,
    reviewed: Iterable[ReviewedRule],
) -> PostApplySyncResult:
    """Regenerate derived rule artifacts and report conditional CSV work."""

    after_parsed = RulesParser(rules_path).parse()
    rule_index_backup = build_rule_index(rules_path, rule_index_path, after_parsed)
    chain_map_backup = build_chain_map(rules_path, chain_map_path)
    warnings = check_conditional_data_updates(
        rules_path=rules_path,
        before_parsed=before_parsed,
        after_parsed=after_parsed,
        apply_result=apply_result,
        reviewed=reviewed,
    )
    return PostApplySyncResult(
        rule_index_path=rule_index_path,
        chain_map_path=chain_map_path,
        rule_index_backup=rule_index_backup,
        chain_map_backup=chain_map_backup,
        rule_count=len(after_parsed.rules),
        warnings=warnings,
    )


def build_rule_index(
    rules_path: Path,
    output_path: Path,
    parsed: ParsedRulesFile | None = None,
) -> Optional[Path]:
    """Write rule_index JSON from the current SatVAL rules file."""

    parsed = parsed or RulesParser(rules_path).parse()
    backup = _backup_existing(output_path)
    entries = _rule_index_entries(parsed)
    data = {
        "metadata": {
            "purpose": f"Complete rule dependency index for {rules_path.name}",
            "scope": "All interaction_rule/2 rules parsed from the current SatVAL rules file.",
            "format_reference": "Entries contain id, head, body, and optional link_demands.",
            "source_file": rules_path.name,
            "source_sha256": hashlib.sha256(rules_path.read_bytes()).hexdigest(),
            "rule_count": len(parsed.rules),
            "primitive_declaration_count": len(parsed.primitives),
            "derived_declaration_count": len(parsed.derived),
            "link_demand_predicates": list(LINK_DEMAND_PREDICATES),
            "notes": [
                "Body predicates are direct dependencies only; transitive dependencies can be obtained by following matching head predicates recursively.",
                "Duplicate body predicates inside the same rule are removed while preserving source order.",
                "link_demands lists direct primitive link/timing predicates present in the rule body.",
            ],
        },
        "rules": entries,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return backup


def build_chain_map(rules_path: Path, output_path: Path) -> Optional[Path]:
    """Write the updater chain-map workbook from the current rules file."""

    try:
        from .chain_map_builder import build_rows, write_workbook
    except Exception as exc:  # pragma: no cover - environment/setup failure
        raise RuntimeError(
            "Could not import local chain_map_builder for xlsx rebuild"
        ) from exc

    backup = _backup_existing(output_path)
    rows = build_rows(rules_path)
    write_workbook(rows, output_path)
    return backup


def check_conditional_data_updates(
    *,
    rules_path: Path,
    before_parsed: ParsedRulesFile,
    after_parsed: ParsedRulesFile,
    apply_result: ApplyResult,
    reviewed: Iterable[ReviewedRule],
) -> list[str]:
    """Return human-review warnings for risk-assessment CSV side tables."""

    data_dir = _find_risk_data_dir(rules_path)
    fact_to_sparta = _load_csv_keys(data_dir / "fact_to_sparta.csv", "fact_name")
    static_facts = _load_csv_keys(data_dir / "static_facts.csv", "fact_name")
    nrs_scores = _load_csv_keys(data_dir / "nrs_scores.csv", "sparta_id")
    cvss_probs = _load_csv_keys(data_dir / "cvss_prob.csv", "cve_id")

    warnings: list[str] = []

    before_heads = {rule.head_predicate for rule in before_parsed.rules}
    after_heads = {rule.head_predicate for rule in after_parsed.rules}
    new_heads = sorted(after_heads - before_heads)
    unmapped_heads = [
        pred for pred in new_heads
        if pred not in fact_to_sparta and pred not in static_facts
    ]
    if unmapped_heads:
        warnings.append(
            "data/fact_to_sparta.csv or data/static_facts.csv review needed for "
            f"new rule head predicate(s): {', '.join(unmapped_heads)}"
        )

    new_primitive_names = sorted({
        name for name in (_predicate_name(decl) for decl in apply_result.new_primitives_added)
        if name
    })
    unclassified_primitives = [
        pred for pred in new_primitive_names
        if pred not in fact_to_sparta and pred not in static_facts
    ]
    if unclassified_primitives:
        warnings.append(
            "data/fact_to_sparta.csv or data/static_facts.csv review needed for "
            f"new primitive predicate(s): {', '.join(unclassified_primitives)}"
        )

    before_sparta_ids = set(before_parsed.sparta_id_to_rules)
    after_sparta_ids = set(after_parsed.sparta_id_to_rules)
    missing_nrs = sorted(
        sid for sid in (after_sparta_ids - before_sparta_ids)
        if sid not in nrs_scores
    )
    if missing_nrs:
        warnings.append(
            "data/nrs_scores.csv review needed for new SPARTA ID(s): "
            f"{', '.join(missing_nrs)}"
        )

    cve_literals = sorted({
        cve
        for rule in reviewed
        for cve in _extract_cve_literals(rule.final_prolog)
        if cve not in cvss_probs
    })
    if cve_literals:
        warnings.append(
            "data/cvss_prob.csv review needed if these literal CVEs should use "
            f"non-default probabilities: {', '.join(cve_literals)}"
        )

    return warnings


def _rule_index_entries(parsed: ParsedRulesFile) -> list[dict]:
    entries: list[dict] = []
    seen_ids: dict[str, int] = {}
    for idx, rule in enumerate(parsed.rules, start=1):
        head, body = _rule_inner(rule.raw_text)
        body_atoms = _split_top_level_commas(body) if body else []
        body_sigs = _dedupe_preserve_order(
            sig for sig in (_atom_signature(atom) for atom in body_atoms) if sig
        )
        link_demands = sorted({
            sig.split("/", 1)[0]
            for sig in body_sigs
            if sig.split("/", 1)[0] in LINK_DEMAND_PREDICATES
        })
        entry = {
            "id": _unique_rule_id(_slug(rule.rule_desc_text) or f"rule_{idx:04d}", seen_ids),
            "head": _atom_signature(head) or f"{rule.head_predicate}/{len(rule.head_args)}",
            "body": body_sigs,
        }
        if link_demands:
            entry["link_demands"] = link_demands
        entries.append(entry)
    return entries


def _find_risk_data_dir(rules_path: Path) -> Path:
    package_dir = Path(__file__).resolve().parent
    project_dir = package_dir.parent
    candidates = [
        project_dir / "risk_assessment" / "data",
        package_dir / "data",
        rules_path.resolve().parent / "data",
    ]
    for candidate in candidates:
        if (candidate / "fact_to_sparta.csv").exists():
            return candidate
    return candidates[0]


def _rule_inner(raw: str) -> tuple[str, str]:
    match = re.search(
        r"interaction_rule\s*\(\s*\((.+->)\)\s*,\s*rule_desc",
        raw,
        re.DOTALL,
    )
    if not match:
        return "", ""
    inner = match.group(1).strip()
    if ":-" not in inner:
        return inner.strip(), ""
    head, body = inner.split(":-", 1)
    return head.strip(), body.strip().rstrip(",").strip()


def _split_top_level_commas(text: str) -> list[str]:
    parts: list[str] = []
    start = 0
    depth = 0
    in_quote = False
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "'":
            if in_quote and i + 1 < len(text) and text[i + 1] == "'":
                i += 2
                continue
            in_quote = not in_quote
        elif not in_quote:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth = max(0, depth - 1)
            elif ch == "," and depth == 0:
                part = text[start:i].strip()
                if part:
                    parts.append(part)
                start = i + 1
        i += 1
    tail = text[start:].strip()
    if tail:
        parts.append(tail)
    return parts


def _atom_signature(atom: str) -> str:
    atom = atom.strip()
    if not atom:
        return ""
    match = re.match(r"^\s*(\w+)\s*\((.*)\)\s*$", atom, re.DOTALL)
    if not match:
        name = atom.split("(", 1)[0].strip()
        return f"{name}/0" if name else ""
    return f"{match.group(1)}/{len(_split_top_level_commas(match.group(2)))}"


def _dedupe_preserve_order(values: Iterable[str]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for value in values:
        if value in seen:
            continue
        seen.add(value)
        out.append(value)
    return out


def _slug(text: str, max_len: int = 100) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return slug[:max_len].rstrip("_")


def _unique_rule_id(base: str, seen_ids: dict[str, int]) -> str:
    count = seen_ids.get(base, 0) + 1
    seen_ids[base] = count
    return base if count == 1 else f"{base}_{count}"


def _predicate_name(decl: str) -> str:
    decl = decl.strip()
    match = re.match(r"(\w+)/\d+", decl)
    if match:
        return match.group(1)
    match = re.match(r"\w+\((\w+)\(", decl)
    if match:
        return match.group(1)
    return ""


def _extract_cve_literals(text: str) -> list[str]:
    return re.findall(r"\b(->:CVE[-_][A-Za-z0-9_.-]+|cve_[A-Za-z0-9_.-]+)\b", text)


def _load_csv_keys(path: Path, column: str) -> set[str]:
    if not path.exists():
        return set()
    with path.open(newline="", encoding="utf-8-sig") as f:
        return {
            (row.get(column) or "").strip()
            for row in csv.DictReader(f)
            if (row.get(column) or "").strip()
        }


def _backup_existing(path: Path) -> Optional[Path]:
    if not path.exists():
        return None
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = path.with_name(f"{path.stem}_backup_{stamp}{path.suffix}")
    shutil.copy2(path, backup)
    return backup
