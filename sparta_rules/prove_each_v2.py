"""Construct and execute a separate logical witness for every v2 rule.

The generated primitive facts are synthetic. This checks that each rule body
can be satisfied through produced predicates with consistent arguments. It
does not assert that a mission UI can emit every synthetic combination or that
the source description guarantees an attack outcome.
"""
from __future__ import annotations

import json
import re
import subprocess
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from satval_rules.verify import xsb_program
from sparta_rules.static_generator import PREDICATE_ARITY
from sparta_rules.trace_graph_v2 import atom_parts

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/01a230a3-292e-7120-9d10-c47b92441870/v2_rulewise_verification"
CATALOG = ROOT / "outputs/01a230a3-292e-7120-9d10-c47b92441870/satval_v2_rule_catalog.json"
ATOM = re.compile(r"\w+\(.*\)")
DIFFERENT = re.compile(r"([A-Z]\w*)\s*\\=\s*([A-Z]\w*)")
SINGLE_VALUED = {"initialMode": 1, "flow": 1, "flowKind": 1,
                 "stencil": 1, "componentOf": 1, "asset": 1}


def clauses(body: str) -> list[str]:
    result, depth, start = [], 0, 0
    for index, char in enumerate(body):
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
        elif char == "," and depth == 0:
            result.append(body[start:index].strip())
            start = index + 1
    result.append(body[start:].strip())
    return result


@dataclass
class State:
    bindings: dict[str, str] = field(default_factory=dict)
    leaves: list[tuple[str, tuple[str, ...]]] = field(default_factory=list)
    different: list[tuple[str, str]] = field(default_factory=list)
    used_rules: list[str] = field(default_factory=list)
    frame: int = 0

    def clone(self) -> "State":
        return State(self.bindings.copy(), self.leaves.copy(), self.different.copy(),
                     self.used_rules.copy(), self.frame)

    def resolve(self, term: str) -> str:
        while term.startswith("?") and term in self.bindings:
            term = self.bindings[term]
        return term

    def unify(self, left: str, right: str) -> bool:
        left, right = self.resolve(left), self.resolve(right)
        if left == right:
            return True
        if left.startswith("?"):
            self.bindings[left] = right
            return True
        if right.startswith("?"):
            self.bindings[right] = left
            return True
        return False


class WitnessBuilder:
    def __init__(self, rules: list[dict]):
        self.by_head: dict[str, list[dict]] = defaultdict(list)
        for rule in rules:
            self.by_head[atom_parts(rule["head"])[0]].append(rule)
        for rows in self.by_head.values():
            rows.sort(key=lambda r: len(clauses(r["body"])))
        # A body with few clauses can still enter a long recursive dependency
        # chain. Prefer producers with the shortest route to primitive facts.
        self.rule_cost = {rule["id"]: float("inf") for rule in rules}
        for _ in range(len(rules)):
            changed = False
            for rule in rules:
                cost = 1
                for clause in clauses(rule["body"]):
                    if DIFFERENT.fullmatch(clause):
                        cost += 1
                        continue
                    name = atom_parts(clause)[0]
                    if name in PREDICATE_ARITY:
                        cost += 1
                    else:
                        cost += min((self.rule_cost[row["id"]]
                                    for row in self.by_head.get(name, [])),
                                    default=float("inf"))
                if cost < self.rule_cost[rule["id"]]:
                    self.rule_cost[rule["id"]] = cost
                    changed = True
            if not changed:
                break
        self.steps = 0
        self.max_steps = 25000
        self.required: set[str] = set()
        self.forbidden: set[str] = set()

    @staticmethod
    def terms(raw: str, frame: int) -> tuple[str, tuple[str, ...]]:
        name, args = atom_parts(raw)
        return name, tuple(f"?{frame}:{arg}" if arg and arg[0].isupper() else arg
                           for arg in args)

    def expand(self, pending: list[tuple[str, tuple[str, ...]] | tuple[str, str, str]],
               state: State, ancestors: tuple[str, ...], depth: int = 0) -> State | None:
        self.steps += 1
        if self.steps > self.max_steps or depth > 100:
            return None
        if not pending:
            return state if self.required <= set(state.used_rules) and all(
                state.resolve(a) != state.resolve(b) for a, b in state.different) else None
        goal, rest = pending[0], pending[1:]
        if goal[0] == "__return__":
            return self.expand(rest, state, ancestors[:-1], depth + 1)
        if goal[0] == "__different__":
            state.different.append((goal[1], goal[2]))
            return self.expand(rest, state, ancestors, depth + 1)
        name, args = goal
        if name in PREDICATE_ARITY:
            if name in SINGLE_VALUED:
                key_size = SINGLE_VALUED[name]
                for old_name, old_args in state.leaves:
                    if old_name != name or not all(
                            state.resolve(a) == state.resolve(b)
                            for a, b in zip(args[:key_size], old_args[:key_size])):
                        continue
                    if not all(state.unify(a, b) for a, b in zip(args, old_args)):
                        return None
            state.leaves.append((name, args))
            return self.expand(rest, state, ancestors, depth + 1)
        candidates = sorted(self.by_head.get(name, []),
                            key=lambda row: (row["id"] not in self.required,
                                             self.rule_cost[row["id"]],
                                             len(clauses(row["body"]))))
        for producer in candidates:
            if producer["id"] in ancestors or producer["id"] in self.forbidden:
                continue
            branch = state.clone()
            branch.frame += 1
            head_name, head_args = self.terms(producer["head"], branch.frame)
            if head_name != name or len(head_args) != len(args):
                continue
            if not all(branch.unify(a, b) for a, b in zip(args, head_args)):
                continue
            branch.used_rules.append(producer["id"])
            next_goals = self.body_goals(producer["body"], branch.frame)
            answer = self.expand(next_goals + [("__return__", producer["id"])] + rest, branch,
                                 ancestors + (producer["id"],), depth + 1)
            if answer is not None:
                return answer
        return None

    def body_goals(self, body: str, frame: int):
        goals = []
        for clause in clauses(body):
            if ATOM.fullmatch(clause):
                goals.append(self.terms(clause, frame))
            elif match := DIFFERENT.fullmatch(clause):
                goals.append(("__different__", f"?{frame}:{match.group(1)}",
                              f"?{frame}:{match.group(2)}"))
            else:
                raise ValueError(f"Unsupported body goal: {clause}")
        return goals

    def build(self, rule: dict, required: set[str] | None = None,
              max_steps: int = 25000,
              forbidden: set[str] | None = None) -> dict:
        self.steps = 0
        self.max_steps = max_steps
        self.required = required or set()
        self.forbidden = forbidden or set()
        state = State(frame=1)
        head_name, head_args = self.terms(rule["head"], 1)
        answer = self.expand(self.body_goals(rule["body"], 1), state,
                             (rule["id"],))
        if answer is None:
            return {"id": rule["id"], "tech": rule["tech"], "status": "no_witness",
                    "search_steps": self.steps, "required_rules": sorted(self.required)}
        symbols: dict[str, str] = {}

        def ground(term: str) -> str:
            term = answer.resolve(term)
            if not term.startswith("?"):
                return term
            return symbols.setdefault(term, f"w{rule['id'][3:]}v{len(symbols)+1}")

        facts = sorted({f"{name}({','.join(ground(arg) for arg in args)})"
                        for name, args in answer.leaves})
        head = f"{head_name}({','.join(ground(arg) for arg in head_args)})"
        return {"id": rule["id"], "tech": rule["tech"],
                "status": "constructed", "head": head, "facts": facts,
                "different": [[ground(a), ground(b)] for a, b in answer.different],
                "source_rules": answer.used_rules, "search_steps": self.steps,
                "required_rules": sorted(self.required)}


def main() -> int:
    rules = json.loads(CATALOG.read_text(encoding="utf-8"))
    builder = WitnessBuilder(rules)
    rows = [builder.build(rule) for rule in rules]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "witnesses.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    unresolved = [r for r in rows if r["status"] != "constructed"]
    if unresolved:
        print(json.dumps({"rules": len(rows), "constructed": len(rows)-len(unresolved),
                          "unresolved": unresolved[:30]}, ensure_ascii=False))
        return 1
    text = (ROOT / "satval_rules_v2.P").read_text(encoding="utf-8")
    prefix = xsb_program(text, {"id": "template", "facts": [], "yes": ["true"], "no": []}).split("run :-", 1)[0]
    fixtures = OUT / "fixtures"
    fixtures.mkdir(exist_ok=True)
    for rule, row in zip(rules, rows):
        marker = "ruleWitness" + rule["id"].replace("-", "")
        head_args = atom_parts(rule["head"])[1]
        marker_head = f"{marker}({','.join(head_args)})"
        program = prefix + "\n".join(fact + "." for fact in row["facts"]) + "\n"
        program += f"{marker_head} :- {rule['body']}.\n"
        query = f"{marker}({','.join(atom_parts(row['head'])[1])})"
        program += f"run :- (({query}) -> writeln('PASS:{rule['id']}') ; writeln('FAIL:{rule['id']}')), halt.\n"
        name = rule["id"].lower().replace("-", "")
        (fixtures / f"{name}.P").write_text(program, encoding="utf-8")
        (fixtures / f"{name}.xsb").write_text(f"['/tmp/{name}.P'],run.\n", encoding="ascii")
    (OUT / "cases.txt").write_text("\n".join(r["id"].lower().replace("-", "") for r in rows)+"\n",
                                   encoding="ascii", newline="\n")
    shell = "cp /audit/fixtures/*.P /tmp/; while read name; do /root/XSB/bin/xsb --quietload < \"/audit/fixtures/$name.xsb\"; done < /audit/cases.txt"
    command = ["docker", "run", "--rm", "--network", "none", "--mount",
               f"type=bind,source={OUT.resolve()},target=/audit,readonly",
               "wilbercui/mulval", "bash", "-lc", shell]
    result = subprocess.run(command, capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=900)
    log = result.stdout + "\n" + result.stderr
    (OUT / "xsb.log").write_text(log, encoding="utf-8")
    passes = set(re.findall(r"PASS:(V2-\d+)", log))
    fails = set(re.findall(r"FAIL:(V2-\d+)", log))
    errors = [line for line in log.splitlines() if "++Error" in line or "Abort" in line]
    missing = [r["id"] for r in rows if r["id"] not in passes]
    report = {"rules": len(rows), "constructed": len(rows)-len(unresolved),
              "xsb_passed": len(passes), "xsb_failed": sorted(fails),
              "xsb_missing": missing, "xsb_errors": errors[:30],
              "returncode": result.returncode,
              "scope": "Synthetic primitive witness for each rule body; not a real mission configuration or semantic guarantee"}
    (OUT / "verification.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))
    return 0 if len(passes) == len(rows) and not fails and not errors and result.returncode == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
