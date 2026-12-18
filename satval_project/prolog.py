"""Lossless statement framing and a deliberately small, non-executing term parser.

This is not a Prolog interpreter. Unsupported syntax remains an opaque statement;
it is never discarded or evaluated while importing a project.
"""
from __future__ import annotations

from dataclasses import dataclass
import re


IDENTIFIER = re.compile(r"[a-z][A-Za-z0-9_]*\Z")
ATOM = re.compile(r"[a-z][A-Za-z0-9_]*\Z")
VARIABLE = re.compile(r"[A-Z_][A-Za-z0-9_]*\Z")
NUMBER = re.compile(r"[+-]?(?:\d+(?:\.\d+)?)(?:[eE][+-]?\d+)?\Z")


def lexical_spans(text: str):
    """Yield the start and end of each comment or quoted literal."""
    i = 0
    while i < len(text):
        if text[i] == "%":
            end = text.find("\n", i)
            end = len(text) if end < 0 else end
            yield i, end
            i = end
        elif text.startswith("/*", i):
            end = text.find("*/", i + 2)
            end = len(text) if end < 0 else end + 2
            yield i, end
            i = end
        elif text[i] in "'\"":
            quote, start = text[i], i
            i += 1
            while i < len(text):
                if text[i] == "\\":
                    i = min(i + 2, len(text))
                elif text[i] == quote:
                    if i + 1 < len(text) and text[i + 1] == quote:
                        i += 2
                    else:
                        i += 1
                        break
                else:
                    i += 1
            yield start, i
        else:
            i += 1


def code_mask(text: str) -> str:
    """Replace comments and quoted contents with spaces, retaining offsets."""
    out = list(text)
    for start, end in lexical_spans(text):
        out[start:end] = " " * (end - start)
        if text[start] in "'\"":
            # A quoted literal is a nonempty argument.
            out[start] = "Q"
    return "".join(out)


def strip_comments(text: str) -> str:
    """Strip comments without touching quoted strings."""
    out = list(text)
    for start, end in lexical_spans(text):
        if text[start] in "%/":
            out[start:end] = re.sub(r"[^\r\n]", " ", text[start:end])
    return "".join(out)


def split_statements(text: str) -> list[str]:
    """Frame full stops outside terms, quotes and comments; retain all text."""
    mask = code_mask(text)
    start, depth, parts = 0, 0, []
    for i, ch in enumerate(mask):
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth = max(0, depth - 1)
        elif ch == "." and depth == 0:
            # A full stop must be followed by layout/comment/EOF, not a digit.
            if i + 1 < len(mask) and not mask[i + 1].isspace():
                continue
            parts.append(text[start:i + 1])
            start = i + 1
    if start < len(text):
        parts.append(text[start:])
    return parts


def split_args(text: str) -> list[str]:
    if not text.strip():
        return []
    mask = code_mask(text)
    start, depth, args = 0, 0, []
    for i, ch in enumerate(mask):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth < 0:
                raise ValueError("Unbalanced term")
        elif ch == "," and depth == 0:
            args.append(text[start:i].strip())
            start = i + 1
    if depth:
        raise ValueError("Unbalanced term")
    args.append(text[start:].strip())
    if any(not arg for arg in args):
        raise ValueError("Empty argument")
    return args


def valid_term(text: str) -> bool:
    text = text.strip()
    if ATOM.fullmatch(text) or VARIABLE.fullmatch(text) or NUMBER.fullmatch(text):
        return True
    if text.startswith(("'", '"')):
        # The entire term must be a single closed quoted value.
        quote, i = text[0], 1
        while i < len(text):
            if text[i] == "\\":
                i += 2
            elif text[i] == quote:
                if i + 1 < len(text) and text[i + 1] == quote:
                    i += 2
                else:
                    return i == len(text) - 1
            else:
                i += 1
        return False
    return parse_term(text) is not None


@dataclass
class Fact:
    predicate: str
    arguments: list[str]

    def __post_init__(self) -> None:
        if not isinstance(self.predicate, str) or not IDENTIFIER.fullmatch(self.predicate):
            raise ValueError(f"Invalid predicate: {self.predicate!r}")
        if not isinstance(self.arguments, list) or any(
            not isinstance(arg, str) or not valid_term(arg) for arg in self.arguments
        ):
            raise ValueError(f"Invalid arguments for {self.predicate}")

    @property
    def signature(self) -> str:
        return f"{self.predicate}/{len(self.arguments)}"

    def render(self) -> str:
        if not self.arguments:
            return self.predicate
        return f"{self.predicate}({', '.join(self.arguments)})"

    def to_dict(self) -> dict:
        return {"predicate": self.predicate, "arguments": list(self.arguments)}


def parse_term(text: str) -> Fact | None:
    text = strip_comments(text).strip()
    if ATOM.fullmatch(text):
        return Fact(text, [])
    match = re.fullmatch(r"([a-z][A-Za-z0-9_]*)\s*\((.*)\)", text, re.DOTALL)
    if not match:
        return None
    try:
        args = split_args(match.group(2))
        if not args or not all(valid_term(arg) for arg in args):
            return None
        return Fact(match.group(1), args)
    except ValueError:
        return None


def parse_fact(text: str) -> Fact | None:
    clean = strip_comments(text).strip()
    if not clean.endswith("."):
        return None
    return parse_term(clean[:-1])


@dataclass
class Statement:
    id: str
    source: str
    fact: Fact | None = None

    @property
    def opaque(self) -> bool:
        return self.fact is None and bool(strip_comments(self.source).strip())

    def render(self) -> str:
        if self.fact is None or self.fact == parse_fact(self.source):
            return self.source
        mask = code_mask(self.source)
        first = next((i for i, ch in enumerate(mask) if not ch.isspace()), len(mask))
        return self.source[:first] + self.fact.render() + "."

    def to_dict(self) -> dict:
        return {"id": self.id, "source": self.source,
                "fact": self.fact.to_dict() if self.fact else None}


def parse_document(text: str) -> list[Statement]:
    return [Statement(f"s{i:06d}", part, parse_fact(part))
            for i, part in enumerate(split_statements(text), 1)]
