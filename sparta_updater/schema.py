"""Check a v2 interaction clause against the selected file's declarations."""
import re

from satval_project.prolog import code_mask
from .chain_map_builder import atom_signature, split_top_level_commas
from .interaction import interactions
from .models import ParsedRulesFile


_COMPARISON = re.compile(r"(?:\\==|\\=|==|=:=|=\\=|=<|>=|[=<>]|\bis\b)")


def declared_signatures(parsed: ParsedRulesFile) -> tuple[set[str], set[str]]:
    return ({f"{p.name}/{p.arity}" for p in parsed.primitives},
            {f"{p.name}/{p.arity}" for p in parsed.derived})


def _body_calls(goal: str):
    # not/1 and prefix negation take a goal. Terms inside data arguments
    # (including quoted commas and compound values) are not predicate calls.
    goal = goal.strip()
    if goal.startswith(r"\+"):
        yield from _body_calls(goal[2:])
    elif goal.startswith("(") and goal.endswith(")"):
        for part in split_top_level_commas(goal[1:-1]):
            yield from _body_calls(part)
    else:
        negated = re.fullmatch(r"not\s*\((.*)\)", goal, re.DOTALL)
        if negated:
            yield from _body_calls(negated[1])
        else:
            if goal in {"true", "fail"}:
                return
            # Comparisons and arithmetic compare data terms. An operator inside
            # a quoted value or inside a predicate argument is not a body goal.
            mask = code_mask(goal)
            for op in _COMPARISON.finditer(mask):
                prefix = mask[:op.start()]
                if (prefix.strip() and mask[op.end():].strip()
                        and prefix.count("(") == prefix.count(")")
                        and prefix.count("[") == prefix.count("]")):
                    return
            yield atom_signature(goal)


def predicate_errors(text: str, primitives: set[str], derived: set[str], tabled: set[str]) -> list[str]:
    errors = []
    available = primitives | derived
    for sig in sorted(primitives & derived):
        errors.append(f"{sig} has both primitive and derived declarations")
    for sig in sorted(tabled - derived):
        errors.append(f"tabled predicate {sig} is not declared as derived")
    for rule in interactions(text):
        if not rule.head or not rule.descriptor:
            errors.append("invalid interaction_rule wrapper or missing rule_desc")
            continue
        head = atom_signature(rule.head)
        if head not in derived:
            errors.append(f"head predicate {head} is not declared as derived")
        for atom in split_top_level_commas(rule.body):
            for signature in _body_calls(atom):
                if signature not in available:
                    errors.append(f"body predicate {signature} is not declared")
    return list(dict.fromkeys(errors))
