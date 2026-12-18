#!/usr/bin/env python
"""Build the SPARTA updater chain-map workbook from a SatVAL rules file.

The chain sheet is machine-readable. The description sheet records the same
source rows and the ruleset digest for review.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import tempfile
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Iterable

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from satval_project.prolog import code_mask
from .interaction import interactions
from . import config
from .models import ParsedRulesFile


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
    parts = []
    depth = start = 0
    for i, char in enumerate(code_mask(text)):
        if char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
        elif char == "," and depth == 0:
            parts.append(text[start:i].strip())
            start = i + 1
    if text[start:].strip():
        parts.append(text[start:].strip())
    return parts


def atom_signature(atom: str) -> str:
    if re.fullmatch(r"\s*\w+\s*\\=\s*\w+\s*", code_mask(atom)):
        return r"\=/2"
    m = re.match(r"^\s*(\w+)\s*\((.*)\)\s*$", atom, re.DOTALL)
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
    rule = next(interactions(raw), None)
    return (rule.head, rule.body) if rule else ("", "")


def format_join(values: Iterable[str]) -> str:
    return ", ".join(v for v in values if v)


def build_rows(rules_path: Path) -> list[dict[str, str]]:
    from .parser import RulesParser

    return rows_for(RulesParser(rules_path).parse())


def source_rule_id(lines: list[str], line_start: int) -> str | None:
    tag = re.match(r"^%\s+(V2-\d+)\s+", lines[line_start - 2]) if line_start > 1 else None
    return tag[1] if tag else None


def rows_for(parsed: ParsedRulesFile) -> list[dict[str, str]]:
    lines = parsed.raw_text.splitlines()
    rows: list[dict[str, str]] = []

    for idx, rule in enumerate(parsed.rules, start=1):
        # V2 source tags survive the removal of intervening clauses in a holdout.
        rule_id = source_rule_id(lines, rule.line_start) or f"R{idx:04d}"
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
    if len(row_by_id) != len(rows):
        raise ValueError("Rule IDs must be unique within the selected rules file.")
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


def write_workbook(rows: list[dict[str, str]], output: Path, *, rules_path: Path | None = None) -> None:
    wb = load_workbook(output) if output.exists() else Workbook()
    if "Rule_Chain_Map" in wb.sheetnames:
        ws = wb["Rule_Chain_Map"]
    else:
        ws = wb.active
        ws.title = "Rule_Chain_Map"
    ws.delete_rows(1, ws.max_row)
    ws.append(HEADERS)
    for row in rows:
        ws.append([int(row[h]) if h == "Line" else float(row[h]) if h == "Weight" else row[h] for h in HEADERS])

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
    def resize_table(sheet, ref):
        if not sheet.tables:
            sheet.auto_filter.ref = ref
        for table in sheet.tables.values():
            table.ref = ref
            if table.autoFilter is not None:
                table.autoFilter.ref = ref

    resize_table(ws, ws.dimensions)

    if rules_path is not None:
        desc = wb["Rule_Descriptions"] if "Rule_Descriptions" in wb.sheetnames else wb.create_sheet("Rule_Descriptions")
        desc.delete_rows(9, max(0, desc.max_row - 8))
        if not desc["B2"].value:
            desc["B2"] = "SatVAL 규칙 설명"
        desc["B5"] = f"{rules_path.name}   SHA-256  {hashlib.sha256(rules_path.read_bytes()).hexdigest()}"
        labels = ("Rule ID", "TECH ID", "원문 설명 (rule_desc)", "전제조건 (Body)", "결과 (Head)", "가중치", "원본 행")
        for col, label in enumerate(labels, 2):
            cell = desc.cell(9, col, label)
            cell.fill, cell.font = header_fill, header_font
        from openpyxl.styles import Alignment
        for n, row in enumerate(rows, 10):
            tech = row["TechniqueCode"]
            tech = re.sub(r"^([A-Z]+-\d+)-(\d+)$", r"\1.\2", tech)
            body = row["BodyAtoms"].replace("; ", "\n")
            values = (row["RuleID"], tech, row["Description"], body, row["Head"],
                      float(row["Weight"]), int(row["Line"]))
            for col, value in enumerate(values, 2):
                cell = desc.cell(n, col, value)
                cell.alignment = Alignment(wrap_text=True, vertical="center")
            desc.row_dimensions[n].height = 16 * (1 + body.count("\n"))
        for col, width in zip("BCDEFGH", (16, 18, 66, 74, 68, 13, 13)):
            desc.column_dimensions[col].width = width
        desc.freeze_panes = "A10"
        resize_table(desc, f"B9:H{9 + len(rows)}")

    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=output.parent, suffix=".xlsx", delete=False) as tmp:
        temporary = Path(tmp.name)
    try:
        wb.save(temporary)
        wb.close()
        os.replace(temporary, output)
    finally:
        temporary.unlink(missing_ok=True)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build satval_tactic_chain_map.xlsx from SatVAL rules."
    )
    parser.add_argument("--rules", type=Path, default=config.RULES_FILE)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--no-backup", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    rules_path = args.rules if args.rules.is_absolute() else ROOT / args.rules
    output = ROOT / args.output if args.output else config.chain_path_for(rules_path)
    if not rules_path.exists():
        raise SystemExit(f"rules file not found: {rules_path}")

    if output.exists() and not args.no_backup:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup = output.with_name(f"{output.stem}_backup_{stamp}{output.suffix}")
        shutil.copy2(output, backup)
        print(f"[backup] {backup}")

    rows = build_rows(rules_path)
    write_workbook(rows, output, rules_path=rules_path)

    with_edges = sum(1 for row in rows if row["PrereqRuleIDs"] or row["ChainsToRuleIDs"])
    print(f"[saved] {output}")
    print(f"[summary] rules={len(rows)} rows_with_edges={with_edges}")


if __name__ == "__main__":
    main()
