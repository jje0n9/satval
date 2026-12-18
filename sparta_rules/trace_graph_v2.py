"""Trace syntactic rule dependencies for prior natural-language TECH edges.

This is an audit aid. A matched predicate path does not prove that all body
conjuncts can be grounded together in one scenario.
"""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict, deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/01a230a3-292e-7120-9d10-c47b92441870"


def atom_parts(atom):
    match = re.fullmatch(r"(\w+)\((.*)\)", atom.strip())
    if not match:
        raise ValueError(atom)
    return match.group(1), tuple(part.strip() for part in match.group(2).split(","))


def compatible(left, right):
    ln, la = atom_parts(left)
    rn, ra = atom_parts(right)
    if ln != rn or len(la) != len(ra):
        return False
    return all(a == b or a[0].isupper() or b[0].isupper() or a[0] == "_" or b[0] == "_"
               for a, b in zip(la, ra))


def conjuncts(body):
    result, depth, start = [], 0, 0
    for pos, char in enumerate(body):
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
        elif char == "," and depth == 0:
            result.append(body[start:pos].strip())
            start = pos + 1
    result.append(body[start:].strip())
    # Prolog comparison goals constrain bound variables but are not predicate
    # dependencies with a producer rule.
    return [part for part in result if re.fullmatch(r"\w+\(.*\)", part)]


def run():
    rules = json.loads((OUT / "satval_v2_rule_catalog.json").read_text(encoding="utf-8"))
    graph = json.loads((ROOT / "tmp/sparta-xlsx-review-20261202/graph-static-contract-v3.json").read_text(encoding="utf-8"))
    by_tech = defaultdict(list)
    by_head = defaultdict(list)
    for rule in rules:
        by_tech[rule["tech"]].append(rule)
        by_head[atom_parts(rule["head"])[0]].append(rule)
    adjacency = defaultdict(list)
    for target in rules:
        for body_atom in conjuncts(target["body"]):
            name = atom_parts(body_atom)[0]
            for source in by_head[name]:
                if source["id"] != target["id"] and compatible(source["head"], body_atom):
                    adjacency[source["id"]].append(target["id"])
    rule_by_id = {rule["id"]: rule for rule in rules}
    from sparta_rules.prove_each_v2 import WitnessBuilder
    from sparta_rules.verify_edges_v2 import build_path
    witness_builder = WitnessBuilder(rules)
    results = []
    for edge in graph["edges"]:
        source_tech, target_tech = edge["source"], edge["target"]
        queue = deque((rule["id"], [rule["id"]]) for rule in by_tech[source_tech])
        seen = {rule["id"] for rule in by_tech[source_tech]}
        found = None
        while queue:
            node, path = queue.popleft()
            if len(path) > 1 and rule_by_id[node]["tech"] == target_tech:
                if build_path(path, rule_by_id, witness_builder)["status"] == "constructed":
                    found = path
                    break
                continue
            for child in adjacency[node]:
                if child in path:
                    continue
                if child not in seen or rule_by_id[child]["tech"] == target_tech:
                    if rule_by_id[child]["tech"] != target_tech:
                        seen.add(child)
                    queue.append((child, path + [child]))
        results.append({"edge": edge["id"], "source": source_tech,
                        "target": target_tech, "rule_path": found,
                        "path_techniques": [rule_by_id[item]["tech"] for item in found] if found else []})
    counts = Counter("direct" if result["rule_path"] and len(result["rule_path"]) == 2 else
                     "indirect" if result["rule_path"] else "untraced" for result in results)
    report = {"counts": dict(counts), "rows": results}
    (OUT / "v2_graph_trace.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"counts": dict(counts),
                      "untraced": [(x["source"], x["target"]) for x in results if not x["rule_path"]][:75]},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    run()
