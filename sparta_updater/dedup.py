"""Deduplicate reviewed rule bodies while preserving quoted Prolog values."""
import re

from satval_project.prolog import lexical_spans, strip_comments
from .interaction import interactions
from .chain_map_builder import split_top_level_commas


def extract_rule_blocks(prolog_text: str) -> list[tuple[str, str | None]]:
    blocks = []
    end = 0
    for rule in interactions(prolog_text):
        if not rule.head:
            continue
        if end < rule.start:
            blocks.append((prolog_text[end:rule.start], None))
        raw = prolog_text[rule.start:rule.end]
        blocks.append((raw, rule_signature(raw)))
        end = rule.end
    if end < len(prolog_text):
        blocks.append((prolog_text[end:], None))
    return blocks


def dedup_interaction_rules(prolog_text: str) -> str:
    seen = set()
    parts = []
    for text, signature in extract_rule_blocks(prolog_text):
        if signature is not None:
            if signature in seen:
                continue
            seen.add(signature)
        parts.append(text)
    return "".join(parts)


def _compact(text: str) -> str:
    parts = []
    last = 0
    for start, end in lexical_spans(text):
        parts.append(re.sub(r"\s+", "", text[last:start]))
        parts.append(text[start:end])
        last = end
    parts.append(re.sub(r"\s+", "", text[last:]))
    return "".join(parts)


def rule_signature(rule_text: str) -> str:
    rule = next(interactions(rule_text), None)
    if not rule or not rule.head:
        return _compact(strip_comments(rule_text))
    head = _compact(rule.head)
    if not rule.body:
        return head
    body = sorted(_compact(atom) for atom in split_top_level_commas(rule.body))
    return head + ":-" + ",".join(body)
