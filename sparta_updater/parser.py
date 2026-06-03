"SPARTA updater helper"

import re
from pathlib import Path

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
        return self._parse_from_text(self.raw_text)

    def parse_file(self, path: Path) -> ParsedRulesFile:
        "SPARTA updater helper"
        text = path.read_text(encoding="utf-8")
        return self._parse_from_text(text)

    def parse_text(self, text: str) -> ParsedRulesFile:
        "SPARTA updater helper"
        return self._parse_from_text(text)

    def _parse_from_text(self, text: str) -> ParsedRulesFile:
        "SPARTA updater helper"
        lines = text.split("\n")

        primitives = self._parse_primitives(text)
        derived = self._parse_derived(text)
        tabled = self._parse_tabled(text)
        sections = self._parse_sections(lines)
        rules = self._parse_rules(lines)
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
        )

    # ── Primitive / Derived / Tabled ──────────────────────────

    def _parse_primitives(self, text: str) -> list[PredicateInfo]:
        "SPARTA updater helper"
        results = []
        for m in _PRIMITIVE_RE.finditer(text):
            name = m.group(1)
            args = m.group(2)
            arity = len([a.strip() for a in args.split(",") if a.strip()])
            results.append(PredicateInfo(name=name, arity=arity, kind="primitive"))
        return results

    def _parse_derived(self, text: str) -> list[PredicateInfo]:
        "SPARTA updater helper"
        results = []
        for m in _DERIVED_RE.finditer(text):
            name = m.group(1)
            args = m.group(2)
            arity = len([a.strip() for a in args.split(",") if a.strip()])
            results.append(PredicateInfo(name=name, arity=arity, kind="derived"))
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


    def _parse_rules(self, lines: list[str]) -> list[ExistingRule]:
        "SPARTA updater instruction.\n"
        rules: list[ExistingRule] = []
        text = "\n".join(lines)
        pattern = re.compile(r"interaction_rule\s*\(")
        for m in pattern.finditer(text):
            start_offset = m.start()
            line_start = text[:start_offset].count("\n") + 1

            depth = 0
            j = m.end() - 1
            end_offset = None
            while j < len(text):
                ch = text[j]
                if ch == "'":
                    j += 1
                    while j < len(text):
                        if text[j] == "'":
                            if j + 1 < len(text) and text[j + 1] == "'":
                                j += 2
                            else:
                                break
                        j += 1
                elif ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
                    if depth == 0:
                        end_offset = j + 1
                        break
                j += 1

            if end_offset is None:
                continue

            block_end = end_offset
            if block_end < len(text) and text[block_end] == ".":
                block_end += 1

            raw_block = text[start_offset:block_end]
            line_end = text[:block_end].count("\n") + 1

            rule = self._parse_single_rule(raw_block, line_start, line_end)
            if rule:
                rules.append(rule)

        return rules

    def _parse_single_rule(self, raw: str, line_start: int,
                            line_end: int) -> ExistingRule | None:
        "SPARTA updater helper"
        desc_match = re.search(
            r"rule_desc\(\s*'([^']*)'\s*,\s*([0-9.]+)\s*\)", raw
        )
        if not desc_match:
            return None
        rule_desc_text = desc_match.group(1)
        confidence = float(desc_match.group(2))

        sparta_id = normalize_sparta_id(rule_desc_text)

        inner_match = re.search(
            r"interaction_rule\s*\(\s*\((.+?)\)\s*,\s*rule_desc",
            raw, re.DOTALL
        )
        if not inner_match:
            return None

        inner = inner_match.group(1).strip()

        if ":-" in inner:
            head_part, body_part = inner.split(":-", 1)
        else:
            head_part = inner
            body_part = ""

        head_part = head_part.strip()
        body_part = body_part.strip().rstrip(",").strip()

        head_m = re.match(r"(\w+)\(([^)]*)\)", head_part)
        if not head_m:
            return None
        head_predicate = head_m.group(1)
        head_args = [a.strip() for a in head_m.group(2).split(",") if a.strip()]

        body_predicates = re.findall(r"(\w+)\s*\(", body_part)

        return ExistingRule(
            head_predicate=head_predicate,
            head_args=head_args,
            body_predicates=body_predicates,
            rule_desc_text=rule_desc_text,
            sparta_id=sparta_id,
            confidence=confidence,
            line_start=line_start,
            line_end=line_end,
            raw_text=raw,
        )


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
                    remove_ranges.append((rule.line_start, rule.line_end))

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
