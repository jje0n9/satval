#!/usr/bin/env python
"""Build the SPARTA updater chain-map workbook from a SatVAL rules file.

The updater only consumes the Rule_Chain_Map sheet, so this script writes a
single-sheet workbook with the columns expected by sparta_updater.chain_map.
"""

from __future__ import annotations

import argparse
import re
import shutil
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Iterable

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter


PACKAGE_DIR = Path(__file__).resolve().parent
ROOT = PACKAGE_DIR.parent


HEADERS = [
    "RuleID",
    "Line",
    "TechniqueCode",
    "AllCodes",
    "Description",
    "Weight",
    "Head",
    "HeadSig",
    "BodyAtoms",
    "BodySignatures",
    "ChainingPrereqAtoms",
    "PrereqRuleIDs",
    "PrereqTechniqueCodes",
    "ChainsToRuleIDs",
    "ChainsToTechniqueCodes",
    "ChainsToDescriptions",
]


def split_top_level_commas(text: str) -> list[str]:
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


def atom_signature(atom: str) -> str:
    m = re.match(r"^\s*(\w+)\s*\((.*)\)\s*$", atom)
    if not m:
        name = atom.split("(", 1)[0].strip()
        return f"{name}/0" if name else ""
    name = m.group(1)
    args = split_top_level_commas(m.group(2))
    return f"{name}/{len(args)}"


def technique_code(sparta_id: str | None) -> str:
    if not sparta_id:
        return "HELPER"
    return sparta_id.replace(".", "-")


def all_codes(sparta_id: str | None) -> str:
    if not sparta_id:
        return ""
    code = technique_code(sparta_id)
    codes = [code]
    if "." in sparta_id:
        codes.append(sparta_id.split(".", 1)[0])
    return ", ".join(codes)


def rule_inner(raw: str) -> tuple[str, str]:
    m = re.search(
        r"interaction_rule\s*\(\s*\((.+->)\)\s*,\s*rule_desc",
        raw,
        re.DOTALL,
    )
    if not m:
        return "", ""
    inner = m.group(1).strip()
    if ":-" not in inner:
        return inner.strip(), ""
    head, body = inner.split(":-", 1)
    return head.strip(), body.strip().rstrip(",").strip()


def format_join(values: Iterable[str]) -> str:
    return ", ".join(v for v in values if v)


def build_rows(rules_path: Path) -> list[dict[str, str]]:
    from .parser import RulesParser

    parsed = RulesParser(rules_path).parse()
    rows: list[dict[str, str]] = []

    for idx, rule in enumerate(parsed.rules, start=1):
        rule_id = f"R{idx:04d}"
        head, body = rule_inner(rule.raw_text)
        body_atoms = split_top_level_commas(body) if body else []
        body_sigs = [atom_signature(atom) for atom in body_atoms]
        rows.append({
            "RuleID": rule_id,
            "Line": str(rule.line_start),
            "TechniqueCode": technique_code(rule.sparta_id),
            "AllCodes": all_codes(rule.sparta_id),
            "Description": rule.rule_desc_text,
            "Weight": f"{rule.confidence:g}",
            "Head": head,
            "HeadSig": f"{rule.head_predicate}/{len(rule.head_args)}",
            "BodyAtoms": "; ".join(body_atoms),
            "BodySignatures": ", ".join(body_sigs),
            "ChainingPrereqAtoms": "",
            "PrereqRuleIDs": "",
            "PrereqTechniqueCodes": "",
            "ChainsToRuleIDs": "",
            "ChainsToTechniqueCodes": "",
            "ChainsToDescriptions": "",
        })

    producers_by_sig: dict[str, list[str]] = defaultdict(list)
    row_by_id = {row["RuleID"]: row for row in rows}
    for row in rows:
        producers_by_sig[row["HeadSig"]].append(row["RuleID"])

    prereq_ids_by_rule: dict[str, list[str]] = {row["RuleID"]: [] for row in rows}
    prereq_atoms_by_rule: dict[str, list[str]] = {row["RuleID"]: [] for row in rows}
    chains_to_by_rule: dict[str, list[str]] = {row["RuleID"]: [] for row in rows}

    for row in rows:
        rule_id = row["RuleID"]
        atoms = row["BodyAtoms"].split("; ") if row["BodyAtoms"] else []
        sigs = row["BodySignatures"].split(", ") if row["BodySignatures"] else []
        for atom, sig in zip(atoms, sigs):
            upstream_ids = [
                rid for rid in producers_by_sig.get(sig, [])
                if rid != rule_id
            ]
            if not upstream_ids:
                continue
            prereq_atoms_by_rule[rule_id].append(
                f"{atom} <= {format_join(upstream_ids)}"
            )
            for upstream_id in upstream_ids:
                if upstream_id not in prereq_ids_by_rule[rule_id]:
                    prereq_ids_by_rule[rule_id].append(upstream_id)
                if rule_id not in chains_to_by_rule[upstream_id]:
                    chains_to_by_rule[upstream_id].append(rule_id)

    for row in rows:
        rule_id = row["RuleID"]
        prereq_ids = prereq_ids_by_rule[rule_id]
        chains_to_ids = chains_to_by_rule[rule_id]
        row["ChainingPrereqAtoms"] = "; ".join(prereq_atoms_by_rule[rule_id])
        row["PrereqRuleIDs"] = format_join(prereq_ids)
        row["PrereqTechniqueCodes"] = format_join(
            row_by_id[rid]["TechniqueCode"] for rid in prereq_ids
        )
        row["ChainsToRuleIDs"] = format_join(chains_to_ids)
        row["ChainsToTechniqueCodes"] = format_join(
            row_by_id[rid]["TechniqueCode"] for rid in chains_to_ids
        )
        row["ChainsToDescriptions"] = " || ".join(
            row_by_id[rid]["Description"] for rid in chains_to_ids
        )

    return rows


def write_workbook(rows: list[dict[str, str]], output: Path) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Rule_Chain_Map"
    ws.append(HEADERS)
    for row in rows:
        ws.append([row.get(header, "") for header in HEADERS])

    header_fill = PatternFill("solid", fgColor="1F4E78")
    header_font = Font(color="FFFFFF", bold=True)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font

    widths = {
        "A": 10,
        "B": 8,
        "C": 18,
        "D": 24,
        "E": 80,
        "F": 10,
        "G": 48,
        "H": 18,
        "I": 80,
        "J": 48,
        "K": 80,
        "L": 40,
        "M": 40,
        "N": 40,
        "O": 40,
        "P": 80,
    }
    for col_idx in range(1, len(HEADERS) + 1):
        letter = get_column_letter(col_idx)
        ws.column_dimensions[letter].width = widths.get(letter, 20)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions

    output.parent.mkdir(parents=True, exist_ok=True)
    wb.save(output)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build satval_tactic_chain_map.xlsx from SatVAL rules."
    )
    parser.add_argument("--rules", type=Path, default=ROOT / "SatVAL_rules.P")
    parser.add_argument("--output", type=Path, default=PACKAGE_DIR / "satval_tactic_chain_map.xlsx")
    parser.add_argument("--no-backup", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    rules_path = args.rules if args.rules.is_absolute() else ROOT / args.rules
    output = args.output if args.output.is_absolute() else ROOT / args.output
    if not rules_path.exists():
        raise SystemExit(f"rules file not found: {rules_path}")

    if output.exists() and not args.no_backup:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup = output.with_name(f"{output.stem}_backup_{stamp}{output.suffix}")
        shutil.copy2(output, backup)
        print(f"[backup] {backup}")

    rows = build_rows(rules_path)
    write_workbook(rows, output)

    with_edges = sum(1 for row in rows if row["PrereqRuleIDs"] or row["ChainsToRuleIDs"])
    print(f"[saved] {output}")
    print(f"[summary] rules={len(rows)} rows_with_edges={with_edges}")


if __name__ == "__main__":
    main()
