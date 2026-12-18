"""Find one jointly satisfiable rule path from each active TECH to an IMP."""
from __future__ import annotations

import json
import re
import subprocess
from collections import defaultdict, deque

from satval_rules.verify import xsb_program
from sparta_rules.prove_each_v2 import CATALOG, ROOT, WitnessBuilder
from sparta_rules.trace_graph_v2 import atom_parts, compatible, conjuncts
from sparta_rules.verify_edges_v2 import build_path

OUT = ROOT / "outputs/01a230a3-292e-7120-9d10-c47b92441870/v2_imp_reach.json"
RESULT_DIR = OUT.parent / "v2_imp_reach_verification"
GRAPH = ROOT / "tmp/sparta-xlsx-review-20261202/graph-static-contract-v3.json"


def main() -> int:
    rules = json.loads(CATALOG.read_text(encoding="utf-8"))
    by_id = {r["id"]: r for r in rules}
    by_head = defaultdict(list)
    by_tech = defaultdict(list)
    for r in rules:
        by_head[atom_parts(r["head"])[0]].append(r)
        by_tech[r["tech"]].append(r["id"])
    adjacent = defaultdict(list)
    for target in rules:
        for atom in conjuncts(target["body"]):
            for source in by_head[atom_parts(atom)[0]]:
                if source["id"] != target["id"] and compatible(source["head"], atom):
                    adjacent[source["id"]].append(target["id"])
    builder = WitnessBuilder(rules)
    rows = []
    for tech, starts in by_tech.items():
        if tech == "HELPER":
            continue
        queue = deque([[source] for source in starts])
        visited = {(source, source) for source in starts}
        chosen = None
        attempts = 0
        while queue and attempts < 10000:
            path = queue.popleft()
            node = path[-1]
            if by_id[node]["tech"].startswith("IMP-"):
                attempts += 1
                witness = build_path(path, by_id, builder)
                if witness["status"] == "constructed":
                    chosen = {"path": path, "path_techniques": [by_id[i]["tech"] for i in path],
                              "head": witness["head"], "facts": witness["facts"],
                              "stage_rules": witness["stage_rules"],
                              "stage_heads": witness["stage_heads"]}
                    break
                continue
            for child in adjacent[node]:
                if child in path or len(path) >= 14:
                    continue
                # Nonterminal states are usually interchangeable; IMP targets
                # are still allowed as alternate paths if the first fails.
                key = (child, path[0])
                if key not in visited or by_id[child]["tech"].startswith("IMP-"):
                    if not by_id[child]["tech"].startswith("IMP-"):
                        visited.add(key)
                    queue.append(path + [child])
        rows.append({"tech": tech, "status": "reachable" if chosen else "unresolved",
                     "attempts": attempts, **(chosen or {})})
    OUT.write_text(json.dumps({"count": len(rows), "reachable": sum(r["status"] == "reachable" for r in rows),
                               "rows": rows}, ensure_ascii=False, indent=2), encoding="utf-8")
    unresolved = [r["tech"] for r in rows if r["status"] != "reachable"]
    graph_edges = json.loads(GRAPH.read_text(encoding="utf-8"))["edges"]
    graph_tech = {e["source"] for e in graph_edges} | {e["target"] for e in graph_edges}
    unresolved_in_graph = set(unresolved) & graph_tech
    if unresolved_in_graph != {"EXF-0002.01", "EXF-0002.04"}:
        print(json.dumps({"unexpected_graph_gaps": sorted(unresolved_in_graph)}, ensure_ascii=False))
        return 1
    RESULT_DIR.mkdir(exist_ok=True)
    fixtures = RESULT_DIR / "fixtures"
    fixtures.mkdir(exist_ok=True)
    rule_text = (ROOT / "satval_rules_v2.P").read_text(encoding="utf-8")
    prefix = xsb_program(rule_text, {"id":"template", "facts":[], "yes":["true"], "no":[]}).split("run :-", 1)[0]
    reachable = [r for r in rows if r["status"] == "reachable"]
    for row in reachable:
        name = row["tech"].lower().replace("-", "").replace(".", "")
        program = prefix + "\n".join(f + "." for f in row["facts"]) + "\n"
        queries = []
        for index, (rule_id, head) in enumerate(zip(row["stage_rules"], row["stage_heads"])):
            rule = by_id[rule_id]
            marker = f"impactWitness{name}{index}"
            variables = ",".join(atom_parts(rule["head"])[1])
            program += f"{marker}({variables}) :- {rule['body']}.\n"
            queries.append(f"{marker}({','.join(atom_parts(head)[1])})")
        program += f"run :- (({','.join(queries)}) -> writeln('PASS:{row['tech']}') ; writeln('FAIL:{row['tech']}')), halt.\n"
        (fixtures / f"{name}.P").write_text(program, encoding="utf-8")
        (fixtures / f"{name}.xsb").write_text(f"['/tmp/{name}.P'],run.\n", encoding="ascii")
    (RESULT_DIR / "cases.txt").write_text("\n".join(r["tech"].lower().replace("-", "").replace(".", "") for r in reachable)+"\n", encoding="ascii", newline="\n")
    shell = "cp /audit/fixtures/*.P /tmp/; while read name; do /root/XSB/bin/xsb --quietload < \"/audit/fixtures/$name.xsb\"; done < /audit/cases.txt"
    command = ["docker", "run", "--rm", "--network", "none", "--mount",
               f"type=bind,source={RESULT_DIR.resolve()},target=/audit,readonly",
               "wilbercui/mulval", "bash", "-lc", shell]
    result = subprocess.run(command, capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=900)
    log = result.stdout + "\n" + result.stderr
    (RESULT_DIR / "xsb.log").write_text(log, encoding="utf-8")
    passes = set(re.findall(r"PASS:([A-Z]+-\d+(?:\.\d+)?)", log))
    fails = set(re.findall(r"FAIL:([A-Z]+-\d+(?:\.\d+)?)", log))
    report = {"techniques":len(rows), "xsb_reachable":len(passes),
              "unresolved_not_in_graph": len(set(unresolved)-graph_tech),
              "unresolved_in_graph":sorted(unresolved_in_graph),
              "xsb_failed":sorted(fails),
              "xsb_missing":sorted({r["tech"] for r in reachable}-passes),
              "returncode":result.returncode}
    (RESULT_DIR / "verification.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))
    return 0 if len(passes)==len(reachable) and not fails and result.returncode==0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
