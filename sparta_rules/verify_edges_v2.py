"""Check each natural-graph rule path as one executable, grounded chain.

The witness leaves are synthetic UI/static facts.  A bridge predicate is
temporarily treated as a leaf while building a later step, then its synthetic
fact is removed and proved by the preceding rule.  This detects rule paths
that match by predicate name but cannot be joined or only prove cyclically.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from satval_rules.verify import xsb_program
from sparta_rules.prove_each_v2 import CATALOG, ROOT, WitnessBuilder, PREDICATE_ARITY
from sparta_rules.trace_graph_v2 import atom_parts

OUT = ROOT / "outputs/01a230a3-292e-7120-9d10-c47b92441870/v2_edge_verification"
TRACE = ROOT / "outputs/01a230a3-292e-7120-9d10-c47b92441870/v2_graph_trace.json"
GRAPH = ROOT / "tmp/sparta-xlsx-review-20261202/graph-static-contract-v3.json"


def replace_terms(value: str, mapping: dict[str, str]) -> str:
    for old, new in mapping.items():
        value = re.sub(rf"\b{re.escape(old)}\b", new, value)
    return value


def bridge_fact(facts: list[str], pattern: str) -> str | None:
    name, args = atom_parts(pattern)
    for fact in facts:
        candidate, values = atom_parts(fact)
        if candidate == name and len(values) == len(args):
            if all(a[0].isupper() or a == b for a, b in zip(args, values)):
                return fact
    return None


def align(row: dict, expected: str) -> dict | None:
    name, args = atom_parts(row["head"])
    want_name, want_args = atom_parts(expected)
    if name != want_name or len(args) != len(want_args):
        return None
    mapping = {}
    for arg, want in zip(args, want_args):
        if arg.startswith("w") and "v" in arg:
            if arg in mapping and mapping[arg] != want:
                return None
            mapping[arg] = want
        elif arg != want:
            return None
    return {**row, "head": replace_terms(row["head"], mapping),
            "facts": [replace_terms(f, mapping) for f in row["facts"]],
            "different": [[replace_terms(a, mapping), replace_terms(b, mapping)]
                          for a, b in row["different"]]}


def normalize_static(facts: list[str], heads: list[str],
                     different: list[list[str]]) -> tuple[list[str], list[str], list[str]]:
    # These static.P properties are single valued within a scenario.  Generated
    # witness symbols are free variables: unify them before checking conflicts.
    key_arities = {"initialMode": 1, "flow": 1, "flowKind": 1,
                   "stencil": 1, "componentOf": 1, "asset": 1}
    parent: dict[str, str] = {}

    def find(term: str) -> str:
        while term in parent:
            term = parent[term]
        return term

    def unify(a: str, b: str) -> bool:
        a, b = find(a), find(b)
        if a == b:
            return True
        if a.startswith("w") and "v" in a:
            parent[a] = b
            return True
        if b.startswith("w") and "v" in b:
            parent[b] = a
            return True
        return False

    errors = []
    for _ in range(100):
        seen: dict[tuple[str, tuple[str, ...]], tuple[str, ...]] = {}
        old_size = len(parent)
        for fact in facts:
            name, raw = atom_parts(fact)
            if name not in key_arities:
                continue
            args = tuple(find(x) for x in raw)
            key = (name, args[:key_arities[name]])
            if key in seen:
                if not all(unify(a, b) for a, b in zip(seen[key], args)):
                    errors.append(f"{name}:{seen[key]} vs {args}")
            else:
                seen[key] = args
        if errors or len(parent) == old_size:
            break
    for a, b in different:
        if find(a) == find(b):
            errors.append(f"distinct:{a} vs {b}")
    def render(atom: str) -> str:
        name, args = atom_parts(atom)
        return f"{name}({','.join(find(arg) for arg in args)})"
    return sorted({render(f) for f in facts}), [render(h) for h in heads], errors


def build_path(path: list[str], rules: dict[str, dict], builder: WitnessBuilder) -> dict:
    expected = None
    rows = []
    bridges = []
    for index in range(len(path)-1, -1, -1):
        rule = rules[path[index]]
        prior = rules[path[index-1]]["head"] if index else None
        prior_name = atom_parts(prior)[0] if prior else None
        if prior_name:
            PREDICATE_ARITY[prior_name] = len(atom_parts(prior)[1])
        try:
            row = builder.build(rule, max_steps=25000,
                                forbidden=set(path[index+1:]))
        finally:
            if prior_name:
                PREDICATE_ARITY.pop(prior_name)
        if row["status"] != "constructed":
            return {"status": "no_stage_witness", "rule": rule["id"],
                    "search_steps": row["search_steps"]}
        if expected:
            row = align(row, expected)
            if row is None:
                return {"status": "argument_mismatch", "rule": rule["id"]}
        if set(row["source_rules"]) & set(path[index+1:]):
            return {"status": "cyclic_dependency", "rule": rule["id"]}
        if prior:
            fact = bridge_fact(row["facts"], prior)
            if fact is None:
                return {"status": "bridge_missing", "rule": rule["id"]}
            bridges.append(fact)
            expected = fact
        rows.append(row)
    facts = sorted(set().union(*(set(row["facts"]) for row in rows)) - set(bridges))
    facts, heads, conflicts = normalize_static(facts, [r["head"] for r in rows],
                                              [pair for row in rows for pair in row["different"]])
    if conflicts:
        return {"status": "static_conflict", "conflicts": conflicts[:5]}
    return {"status": "constructed", "head": heads[0],
            "facts": facts, "bridge_facts": bridges,
            "stage_rules": [row["id"] for row in rows],
            "stage_heads": heads}


def main() -> int:
    rules = json.loads(CATALOG.read_text(encoding="utf-8"))
    by_id = {row["id"]: row for row in rules}
    builder = WitnessBuilder(rules)
    trace = json.loads(TRACE.read_text(encoding="utf-8"))["rows"]
    graph = {row["id"]: row for row in json.loads(GRAPH.read_text(encoding="utf-8"))["edges"]}
    rows = []
    for edge in trace:
        if not edge["rule_path"] or graph[edge["edge"]].get("relation_v3") == "removed_direct_effect":
            continue
        witness = build_path(edge["rule_path"], by_id, builder)
        rows.append({"edge": edge["edge"], "source": edge["source"],
                     "target": edge["target"], "rule_path": edge["rule_path"],
                     **witness})
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "witnesses.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    constructed = [r for r in rows if r["status"] == "constructed"]
    failures = [r for r in rows if r["status"] != "constructed"]
    if failures:
        print(json.dumps({"edges": len(rows), "constructed": len(constructed),
                          "unresolved": [{k:v for k,v in r.items() if k not in ("facts",)}
                                         for r in failures]}, ensure_ascii=False))
        return 1
    rule_text = (ROOT / "satval_rules_v2.P").read_text(encoding="utf-8")
    prefix = xsb_program(rule_text, {"id":"template", "facts":[], "yes":["true"], "no":[]}).split("run :-", 1)[0]
    fixtures = OUT / "fixtures"
    fixtures.mkdir(exist_ok=True)
    for row in rows:
        name = row["edge"].lower()
        program = prefix + "\n".join(f + "." for f in row["facts"]) + "\n"
        queries = []
        for index, (rule_id, head) in enumerate(zip(row["stage_rules"], row["stage_heads"])):
            rule = by_id[rule_id]
            marker = f"edgeWitness{name}{index}"
            variables = ",".join(atom_parts(rule["head"])[1])
            program += f"{marker}({variables}) :- {rule['body']}.\n"
            queries.append(f"{marker}({','.join(atom_parts(head)[1])})")
        program += f"run :- (({','.join(queries)}) -> writeln('PASS:{row['edge']}') ; writeln('FAIL:{row['edge']}')), halt.\n"
        (fixtures / f"{name}.P").write_text(program, encoding="utf-8")
        (fixtures / f"{name}.xsb").write_text(f"['/tmp/{name}.P'],run.\n", encoding="ascii")
    (OUT / "cases.txt").write_text("\n".join(r["edge"].lower() for r in rows)+"\n", encoding="ascii", newline="\n")
    shell = "cp /audit/fixtures/*.P /tmp/; while read name; do /root/XSB/bin/xsb --quietload < \"/audit/fixtures/$name.xsb\"; done < /audit/cases.txt"
    command = ["docker", "run", "--rm", "--network", "none", "--mount",
               f"type=bind,source={OUT.resolve()},target=/audit,readonly",
               "wilbercui/mulval", "bash", "-lc", shell]
    result = subprocess.run(command, capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=900)
    log = result.stdout + "\n" + result.stderr
    (OUT / "xsb.log").write_text(log, encoding="utf-8")
    passes = set(re.findall(r"PASS:([EX]\d+)", log))
    fails = set(re.findall(r"FAIL:([EX]\d+)", log))
    errors = [line for line in log.splitlines() if "++Error" in line or "Abort" in line]
    report = {"edges": len(rows), "constructed": len(constructed),
              "xsb_passed": len(passes), "xsb_failed": sorted(fails),
              "xsb_missing": [r["edge"] for r in rows if r["edge"] not in passes],
              "xsb_errors": errors[:30], "returncode": result.returncode,
              "scope": "One synthetic static.P witness for each linked natural graph path"}
    (OUT / "verification.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))
    return 0 if len(passes) == len(rows) and not fails and not errors and result.returncode == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
