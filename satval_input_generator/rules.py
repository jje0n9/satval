# SatVAL rule-index loading.
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional, Dict, Any

from .constants import *
from .models import *
from .utils import *

def split_top_level_args(s: str) -> List[str]:
    args: List[str] = []
    depth = 0
    start = 0
    for i, ch in enumerate(s):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        elif ch == "," and depth == 0:
            args.append(s[start:i].strip())
            start = i + 1
    tail = s[start:].strip()
    if tail:
        args.append(tail)
    return args

def predicate_sig_from_term(term: Any) -> Optional[PredicateSig]:
    if term is None:
        return None
    if isinstance(term, dict):
        name = term.get("name") or term.get("predicate")
        if not name:
            return None
        arity_raw = term.get("arity")
        arity = int(arity_raw) if arity_raw is not None else None
        return PredicateSig(safe_atom(str(name), "predicate.name"), arity)
    text = str(term).strip()
    if not text:
        return None
    if "/" in text and "(" not in text:
        name, arity_s = text.split("/", 1)
        return PredicateSig(safe_atom(name.strip(), "predicate.name"), int(arity_s.strip()))
    m = re.match(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*\((.*)\)\s*$", text, re.DOTALL)
    if m:
        args = split_top_level_args(m.group(2))
        return PredicateSig(safe_atom(m.group(1), "predicate.name"), len(args))
    if ATOM_RE.match(text):
        return PredicateSig(text, None)
    return None

def extract_attack_goal_predicates(static_text: str) -> List[PredicateSig]:
    goals: List[PredicateSig] = []
    for m in ATTACK_GOAL_RE.finditer(static_text):
        pred = predicate_sig_from_term(m.group(1))
        if pred:
            goals.append(pred)
    return sorted({p.key: p for p in goals}.values(), key=lambda p: p.key)

def _rule_entries_from_raw(raw: Any) -> List[dict]:
    if isinstance(raw, list):
        return [e for e in raw if isinstance(e, dict)]
    if not isinstance(raw, dict):
        raise ValueError("rule index must be a mapping or list")
    if isinstance(raw.get("rules"), list):
        return [e for e in raw["rules"] if isinstance(e, dict)]
    if isinstance(raw.get("entries"), list):
        return [e for e in raw["entries"] if isinstance(e, dict)]
    entries: List[dict] = []
    for head, value in raw.items():
        if head in ("metadata", "version"):
            continue
        values = value if isinstance(value, list) else [value]
        for item in values:
            if isinstance(item, dict):
                merged = dict(item)
                merged.setdefault("head", head)
                entries.append(merged)
    return entries

def load_rule_index(path: Optional[Path]) -> List[RuleIndexEntry]:
    if path is None:
        return []
    raw = json.loads(path.read_text(encoding="utf-8-sig"))
    entries: List[RuleIndexEntry] = []
    for item in _rule_entries_from_raw(raw):
        head = predicate_sig_from_term(item.get("head"))
        if head is None:
            continue
        body_raw = item.get("body_predicates", item.get("body", [])) or []
        if isinstance(body_raw, (str, dict)):
            body_raw = [body_raw]
        body = [p for p in (predicate_sig_from_term(v) for v in body_raw) if p]
        link_demands = item.get("link_demands", []) or []
        if isinstance(link_demands, str):
            link_demands = [link_demands]
        entries.append(RuleIndexEntry(
            head=head,
            body=body,
            link_demands=[safe_atom(str(v), "rule_index.link_demands") for v in link_demands],
            rule_id=str(item.get("id", item.get("rule_id"))) if item.get("id", item.get("rule_id")) else None,
        ))
    return entries


def index_rules_text(text: str) -> List[RuleIndexEntry]:
    """Use the selected rules as the authority for default goal-demand slicing."""
    from satval_rules.inspect import index_document
    return [RuleIndexEntry(
        head=predicate_sig_from_term(row["head"]),
        body=[predicate_sig_from_term(term) for term in row["body"]],
        link_demands=row["link_demands"],
        rule_id=row["id"],
    ) for row in index_document(text)["rules"]]

def extract_primitive_predicates_from_rules(rules_text: str) -> set[str]:
    primitives: set[str] = set()
    for line in rules_text.splitlines():
        m = PRIMITIVE_DECL_RE.match(line)
        if not m:
            continue
        pred = predicate_sig_from_term(m.group(1))
        if pred:
            primitives.add(pred.key)
    return primitives

def build_demand_profile(
    static_text: str,
    rule_entries: List[RuleIndexEntry],
    primitive_predicates: Optional[set[str]] = None,
) -> DemandProfile:
    goal_predicates = extract_attack_goal_predicates(static_text)
    primitive_predicates = primitive_predicates or set()
    by_head: Dict[str, List[RuleIndexEntry]] = {}
    for entry in rule_entries:
        by_head.setdefault(entry.head.key, []).append(entry)
        by_head.setdefault(entry.head.name, []).append(entry)

    demanded: Dict[str, PredicateSig] = {p.key: p for p in goal_predicates}
    worklist = list(goal_predicates)
    missing: set[str] = set()
    link_demands: set[str] = set()

    link_predicate_names = {
        "linkCapable",
        "linkPrecedes",
        "temporalCrosslinkStep",
        "gsUplinkOverlapOpportunity",
        "orbitalContact",
    }

    while worklist:
        pred = worklist.pop(0)
        if pred.key in primitive_predicates or pred.key in BUILTIN_LEAF_PREDICATES:
            continue
        entries = by_head.get(pred.key) or by_head.get(pred.name) or []
        if not entries:
            missing.add(pred.key)
            continue
        for entry in entries:
            for demand in entry.link_demands:
                link_demands.add(demand)
            for body_pred in entry.body:
                if body_pred.name in link_predicate_names:
                    link_demands.add(body_pred.name)
                    demanded.setdefault(body_pred.key, body_pred)
                    continue
                if body_pred.key in primitive_predicates or body_pred.key in BUILTIN_LEAF_PREDICATES:
                    demanded.setdefault(body_pred.key, body_pred)
                    continue
                if body_pred.key not in demanded:
                    demanded[body_pred.key] = body_pred
                    worklist.append(body_pred)

    conservative = bool(missing) or not rule_entries
    if conservative:
        link_demands.update({
            "linkCapable",
            "linkPrecedes",
            "temporalCrosslinkStep",
            "gsUplinkOverlapOpportunity",
        })

    return DemandProfile(
        goal_predicates=goal_predicates,
        demanded_predicates=sorted(demanded.values(), key=lambda p: p.key),
        demanded_link_predicates=sorted(link_demands),
        missing_rule_index_entries=sorted(missing),
        conservative=conservative,
    )

__all__ = [name for name in globals() if not name.startswith("__")]
