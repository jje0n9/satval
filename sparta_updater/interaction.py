"""Read interaction_rule wrappers without treating comments or literals as Prolog."""
from dataclasses import dataclass
import re

from satval_project.prolog import code_mask, strip_comments


RULE_START = re.compile(r"\binteraction_rule\s*\(")
_DESC_START = re.compile(r"\s*,\s*(rule_desc)\s*\(")
_TERMINATOR = re.compile(r"\s*\.")
_CALL = re.compile(r"\b(\w+)\s*\(")


def _closing_paren(mask: str, opening: int) -> int | None:
    depth = 0
    for index in range(opening, len(mask)):
        if mask[index] == "(":
            depth += 1
        elif mask[index] == ")":
            depth -= 1
            if depth == 0:
                return index
    return None


@dataclass(frozen=True)
class Interaction:
    start: int
    end: int
    head: str
    body: str
    descriptor: str

    @property
    def head_name(self) -> str:
        match = _CALL.match(code_mask(self.head))
        return match[1] if match else ""

    @property
    def body_names(self) -> list[str]:
        return _CALL.findall(code_mask(self.body))


def interactions(text: str):
    mask = code_mask(text)
    for match in RULE_START.finditer(mask):
        closing = _closing_paren(mask, match.end() - 1)
        if closing is None:
            continue
        end = closing + 1
        period = _TERMINATOR.match(mask, end)
        if period:
            end = period.end()
        first = re.match(r"\s*\(", mask[match.end():closing])
        head = body = descriptor = ""
        if first:
            begin = match.end() + first.end()
            inner_end = _closing_paren(mask, begin - 1)
            desc = _DESC_START.match(mask, inner_end + 1, closing) if inner_end is not None else None
            if desc:
                split = mask.find(":-", begin, inner_end)
                head = strip_comments(text[begin:inner_end if split < 0 else split]).strip()
                if split >= 0:
                    body = strip_comments(text[split + 2:inner_end]).strip()
                descriptor = strip_comments(text[desc.start(1):closing]).strip()
        yield Interaction(match.start(), end, head, body, descriptor)
