"""Check MulVAL graph witnesses against generated static.P leaf facts."""
from __future__ import annotations

import csv
import argparse
import json
from functools import lru_cache
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "outputs/01a230a3-292e-7120-9d10-c47b92441870/v2_generated_static"


def audit(goal_dir: Path) -> dict:
    with (goal_dir / "VERTICES.CSV").open(encoding="utf-8", newline="") as file:
        nodes = {int(row[0]): {"id": int(row[0]), "label": row[1], "type": row[2], "flag": int(row[3])}
                 for row in csv.reader(file)}
    children: dict[int, list[int]] = {node: [] for node in nodes}
    with (goal_dir / "ARCS.CSV").open(encoding="utf-8", newline="") as file:
        edges = list(csv.reader(file))
    for parent, child, *_ in edges:
        children[int(parent)].append(int(child))
    static = {line.strip().removesuffix(".") for line in
              (goal_dir / "static.P").read_text(encoding="utf-8").splitlines()
              if line and not line.startswith("%") and not line.startswith("attackGoal(")}
    evidence = {item["fact"].removesuffix("."): item["sources"] for item in
                json.loads((goal_dir / "static.evidence.json").read_text(encoding="utf-8"))}

    @lru_cache(None)
    def witness(node_id: int, visiting: frozenset[int] = frozenset()):
        if node_id in visiting:
            return None
        node = nodes[node_id]
        if node["type"] == "LEAF":
            return (0, (node_id,)) if node["flag"] == 1 and node["label"] in static else None
        options = []
        for child in children[node_id]:
            result = witness(child, visiting | {node_id})
            if result is not None:
                options.append(result)
        if node["type"] == "AND":
            if len(options) != len(children[node_id]) or not options:
                return None
            path = tuple(x for _, ids in options for x in ids) + (node_id,)
            return (sum(cost for cost, _ in options) + 1, path)
        if node["type"] == "OR":
            if not options:
                return None
            best = min(options, key=lambda row: (row[0], len(row[1])))
            return (best[0], best[1] + (node_id,))
        raise ValueError(f"Unknown graph node type: {node}")

    goal = goal_dir.name
    goal_lines = [line for line in (goal_dir / "static.P").read_text(encoding="utf-8").splitlines()
                  if line.startswith("attackGoal(impact(")]
    if len(goal_lines) != 1:
        raise AssertionError((goal, goal_lines))
    match_goal = re.fullmatch(r"attackGoal\(impact\(([^,]+),'(IMP-\d{4})'\)\)\.", goal_lines[0])
    if not match_goal or match_goal[2] != goal:
        raise AssertionError((goal, goal_lines))
    target = match_goal[1]
    roots = [id for id, node in nodes.items() if node["label"] == f"impact({target},'{goal}')"]
    if len(roots) != 1:
        raise AssertionError((goal, roots))
    result = witness(roots[0])
    if result is None:
        raise AssertionError(f"No proof from emitted static.P facts: {goal}")
    ids = list(dict.fromkeys(result[1]))
    leaves = [nodes[id]["label"] for id in ids if nodes[id]["type"] == "LEAF"]
    if any(leaf not in evidence for leaf in leaves):
        raise AssertionError((goal, [leaf for leaf in leaves if leaf not in evidence]))
    rules = []
    for id in ids:
        if nodes[id]["type"] != "AND":
            continue
        label = nodes[id]["label"]
        match = re.match(r"RULE (\d+) \((.*)\)", label)
        if not match:
            raise AssertionError((goal, label))
        parent = next((nodes[p]["label"] for p, childs in children.items() if id in childs
                       and nodes[p]["type"] == "OR"), "")
        rules.append({"rule_id": f"V2-{int(match[1])+1:04d}", "label": match[2],
                      "result": parent, "preconditions": [nodes[c]["label"] for c in children[id]]})
    fixture_contact = any(any(source.get("fixture") for source in evidence[leaf]) for leaf in leaves)
    output = {"goal": goal, "target": target, "graph_vertices": len(nodes), "graph_arcs": len(edges),
              "proof_rule_count": len(rules), "proof_leaf_count": len(leaves),
              "all_proof_leaves_in_static": all(leaf in static for leaf in leaves),
              "uses_contact_fixture": fixture_contact,
              "rules": rules, "leaves": leaves,
              "leaf_sources": [{"fact": leaf, "sources": evidence[leaf]} for leaf in leaves]}
    (goal_dir / "proof.json").write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    context = ("RF contacts are test calculation inputs, not a fresh orbit computation."
               if fixture_contact else "RF contacts are SatVAL/Orekit computation results recorded in static.evidence.json.")
    lines = [f"# {goal} generated static.P proof", "",
             "This is one minimum-rule MulVAL witness. " + context, "",
             "## Rule path", ""]
    for step, rule in enumerate(rules, 1):
        lines.append(f"{step}. `{rule['rule_id']}` {rule['label']}: `{rule['result']}`")
    lines += ["", "## Static leaves", ""]
    lines.extend(f"- `{leaf}` — `{json.dumps(evidence[leaf], ensure_ascii=False)}`" for leaf in leaves)
    (goal_dir / "proof.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=BASE)
    base = parser.parse_args().base
    rows = [audit(path) for path in sorted((base / "goals").iterdir()) if path.is_dir()]
    assert len(rows) == 8
    (base / "graph_summary.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for row in rows:
        print(f"{row['goal']}: {row['proof_rule_count']} rules, {row['proof_leaf_count']} static leaves, "
              f"{row['graph_vertices']} graph vertices")


if __name__ == "__main__":
    main()
