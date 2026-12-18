"SPARTA updater helper"

import re
from bisect import bisect_left
from pathlib import Path

from satval_project.prolog import code_mask, split_args
from .interaction import interactions

from . import config as _config
from .config import SPARTA_ID_IN_DESC_RE, normalize_sparta_id
from .models import (
    ExistingRule, ParsedRulesFile, PredicateInfo, SectionInfo, Tactic,
)

_SECTION_HEADER_RE = re.compile(
    r"^%\s*(?:\[(EXF|EX|PER|DE|LM|IA|RD|REC|IMP)\]|Tactic:\s+.+\((EXF|EX|PER|DE|LM|IA|RD|REC|IMP)\))\s*$",
    re.IGNORECASE,
)

_COMMON_SECTION_RE = re.compile(
    r"^%\s*(Protocol profile patch|RF\s*/\s*protocol-coupled rules)", re.IGNORECASE
)

_PRIMITIVE_RE = re.compile(r"primitive\((\w+)\(([^)]*)\)\)")
_DERIVED_RE = re.compile(r"derived\((\w+)\(([^)]*)\)\)")

_TABLED_RE = re.compile(r":-\s*table\s+(\w+)/(\d+)")


class RulesParser:
    def __init__(self, rules_path: Path | None = None):
        self.path = rules_path if rules_path is not None else _config.RULES_FILE
        self.raw_text: str = ""

    def parse(self) -> ParsedRulesFile:
        "SPARTA updater helper"
        self.raw_text = self.path.read_text(encoding="utf-8")
        return self._parse_from_text(self.raw_text, self.path)

    def parse_file(self, path: Path) -> ParsedRulesFile:
        "SPARTA updater helper"
        text = path.read_text(encoding="utf-8")
        return self._parse_from_text(text, path)

    def parse_text(self, text: str) -> ParsedRulesFile:
        "SPARTA updater helper"
        return self._parse_from_text(text)

    def _parse_from_text(self, text: str, source_path: Path | None = None) -> ParsedRulesFile:
        "SPARTA updater helper"
        lines = text.split("\n")

        mask = code_mask(text)
        primitives = self._parse_primitives(mask)
        derived = self._parse_derived(mask)
        tabled = self._parse_tabled(mask)
        sections = self._parse_sections(lines)
        rules = self._parse_rules(text)
        id_map = self._build_id_map(rules)

        self._fix_section_rule_lines(sections, rules)

        return ParsedRulesFile(
            primitives=primitives,
            derived=derived,
            tabled=tabled,
            rules=rules,
            sections=sections,
            sparta_id_to_rules=id_map,
            raw_text=text,
            source_path=source_path.resolve() if source_path is not None else None,
        )

    # ── Primitive / Derived / Tabled ──────────────────────────

    def _parse_primitives(self, text: str) -> list[PredicateInfo]:
        "SPARTA updater helper"
        results = []
        for m in _PRIMITIVE_RE.finditer(text):
            name = m.group(1)
            args = m.group(2)
            arguments = tuple(a.strip() for a in args.split(",") if a.strip())
            results.append(PredicateInfo(name, len(arguments), "primitive", arguments))
        return results

    def _parse_derived(self, text: str) -> list[PredicateInfo]:
        "SPARTA updater helper"
        results = []
        for m in _DERIVED_RE.finditer(text):
            name = m.group(1)
            args = m.group(2)
            arguments = tuple(a.strip() for a in args.split(",") if a.strip())
            results.append(PredicateInfo(name, len(arguments), "derived", arguments))
        return results

    def _parse_tabled(self, text: str) -> list[tuple[str, int]]:
        "SPARTA updater helper"
        results = []
        for m in _TABLED_RE.finditer(text):
            name = m.group(1)
            arity = int(m.group(2))
            results.append((name, arity))
        return results


    def _parse_sections(self, lines: list[str]) -> list[SectionInfo]:
        "SPARTA updater helper"
        seen: set[str] = set()
        sections: list[SectionInfo] = []
        for i, line in enumerate(lines):
            m = _SECTION_HEADER_RE.match(line.strip())
            if m:
                tactic_str = next(g for g in m.groups() if g).upper()
                if tactic_str in seen:
                    continue
                seen.add(tactic_str)
                try:
                    tactic = Tactic(tactic_str)
                except ValueError:
                    continue
                sections.append(SectionInfo(
                    tactic=tactic,
                    header_line=i + 1,  # 1-based
                    first_rule_line=0,
                    last_rule_line=0,
                ))
        return sections

    def _fix_section_rule_lines(self, sections: list[SectionInfo],
                                 rules: list[ExistingRule]) -> None:
        "SPARTA updater helper"
        for idx, sec in enumerate(sections):
            next_header = sections[idx + 1].header_line if idx + 1 < len(sections) else float("inf")
            sec_rules = [
                r for r in rules
                if sec.header_line <= r.line_start < next_header
            ]
            if sec_rules:
                sec.first_rule_line = sec_rules[0].line_start
                sec.last_rule_line = sec_rules[-1].line_end
            else:
                sec.first_rule_line = sec.header_line + 2
                sec.last_rule_line = sec.header_line + 2


    def _parse_rules(self, text: str) -> list[ExistingRule]:
        rules = []
        newlines = [m.start() for m in re.finditer("\n", text)]
        for block in interactions(text):
            desc = re.fullmatch(r"rule_desc\s*\(\s*'((?:''|\\.|[^'\\])*)'\s*,\s*([0-9.]+)\s*\)",
                                block.descriptor, re.DOTALL)
            head = re.fullmatch(r"(\w+)\s*\((.*)\)", block.head, re.DOTALL)
            if not head or not desc:
                continue
            try:
                args = split_args(head[2])
                confidence = float(desc[2])
            except ValueError:
                continue
            description = desc[1].replace("''", "'")
            rules.append(ExistingRule(
                head_predicate=head[1], head_args=args, body_predicates=block.body_names,
                rule_desc_text=description, sparta_id=normalize_sparta_id(description),
                confidence=confidence, line_start=bisect_left(newlines, block.start) + 1,
                line_end=bisect_left(newlines, block.end) + 1, raw_text=text[block.start:block.end],
            ))
        return rules


    def _build_id_map(self, rules: list[ExistingRule]) -> dict[str, list[ExistingRule]]:
        "SPARTA updater helper"
        id_map: dict[str, list[ExistingRule]] = {}
        for rule in rules:
            if rule.sparta_id:
                id_map.setdefault(rule.sparta_id, []).append(rule)
        return id_map


    def _find_common_section_start(self, lines: list[str]) -> int:
        "SPARTA updater instruction.\n"
        for i, line in enumerate(lines):
            if _COMMON_SECTION_RE.match(line.strip()):
                return i + 1  # 1-based
        return len(lines) + 1

    def extract_section_text(self, parsed: ParsedRulesFile,
                              tactic: Tactic) -> str:
        "SPARTA updater instruction.\n"
        lines = parsed.raw_text.split("\n")
        for idx, sec in enumerate(parsed.sections):
            if sec.tactic == tactic:
                start = sec.header_line - 1  # 0-based
                if idx + 1 < len(parsed.sections):
                    end = parsed.sections[idx + 1].header_line - 1
                else:
                    common_start = self._find_common_section_start(lines)
                    end = common_start - 1  # 0-based
                return "\n".join(lines[start:end])
        if not parsed.sections:
            return "\n\n".join(rule.raw_text for rule in parsed.rules
                               if rule.sparta_id and rule.sparta_id.startswith(tactic.value + "-"))
        return ""

    def extract_rf_section_text(self, parsed: ParsedRulesFile) -> str:
        "SPARTA updater instruction.\n"
        lines = parsed.raw_text.split("\n")
        common_start = self._find_common_section_start(lines)
        if common_start > len(lines):
            return ""
        return "\n".join(lines[common_start - 1:])

    def remove_rules_for_technique(self, parsed: ParsedRulesFile,
                                    technique_id: str) -> str:
        "SPARTA updater instruction.\n"
        lines = parsed.raw_text.split("\n")
        remove_ranges: list[tuple[int, int]] = []
        for sid, rule_list in parsed.sparta_id_to_rules.items():
            if sid == technique_id or sid.startswith(technique_id + "."):
                for rule in rule_list:
                    start = rule.line_start
                    if start > 1 and re.match(r"^%\s+V2-\d+\s+", lines[start - 2]):
                        start -= 1
                    remove_ranges.append((start, rule.line_end))

        if not remove_ranges:
            return parsed.raw_text

        remove_lines: set[int] = set()
        for start, end in remove_ranges:
            for ln in range(start, end + 1):
                remove_lines.add(ln)

        result_lines = [
            line for i, line in enumerate(lines, 1)
            if i not in remove_lines
        ]
        return "\n".join(result_lines)
