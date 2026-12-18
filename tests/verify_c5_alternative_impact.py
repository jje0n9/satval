"""Evaluate whether C5 supports the distinct software-manipulation IMP goal."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from satval_web.v2 import IMAGE, Inputs, RULES, inputs, read_graph


ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "examples/projects/c5-spychain-scenario5.satval-v2.json"
OUTPUT = ROOT / "tmp/c5_alternative_impact"


def main() -> int:
    js = (
        'import fs from "node:fs"; '
        'import {compileModel} from "./web/src/v2/model.js"; '
        'const m=JSON.parse(fs.readFileSync(process.argv[1],"utf8")).model; '
        'm.scenario.goal="IMP-0012"; m.scenario.target="nos3_sat"; '
        'console.log(JSON.stringify(compileModel(m)));'
    )
    compiled = json.loads(subprocess.check_output(
        ["node", "--input-type=module", "-e", js, str(PROJECT)],
        cwd=ROOT, text=True, encoding="utf-8"))
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for name in ("VERTICES.CSV", "ARCS.CSV"):
        (OUTPUT / name).unlink(missing_ok=True)
    payload = Inputs(**compiled)
    static, facts, notes, _contacts = inputs(payload, OUTPUT)
    (OUTPUT / "static.P").write_text(static, encoding="utf-8")
    (OUTPUT / "rules.P").write_text(RULES.read_text(encoding="utf-8"), encoding="utf-8")
    cmd = ["docker", "run", "--rm", "--pull=never", "--network", "none",
           "--mount", f"type=bind,source={OUTPUT.resolve()},target=/work",
           "-w", "/work", IMAGE, "bash", "-lc",
           "timeout 90 graph_gen.sh /work/static.P -l -r /work/rules.P"]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=110)
    (OUTPUT / "docker.stdout").write_text(proc.stdout, encoding="utf-8")
    (OUTPUT / "docker.stderr").write_text(proc.stderr, encoding="utf-8")
    if (OUTPUT / "VERTICES.CSV").exists() and (OUTPUT / "ARCS.CSV").exists():
        graph = read_graph(OUTPUT, payload.settings["goal"], facts)
    else:
        graph = {"reachable": False, "nodes": [], "edges": []}
    summary = {
        "goal": payload.settings["goal"],
        "reachable": graph.get("reachable"),
        "node_count": len(graph.get("nodes", [])),
        "edge_count": len(graph.get("edges", [])),
        "docker_returncode": proc.returncode,
        "log_tail": (OUTPUT / "xsb_log.txt").read_text(encoding="utf-8", errors="replace")[-1200:]
        if (OUTPUT / "xsb_log.txt").exists() else "",
        "notes": notes,
    }
    techniques = {node.get("sparta_id") for node in graph.get("nodes", [])
                  if node.get("kind") == "AND"}
    expected = {"IA-0009.02", "IA-0001.02", "EX-0010", "DE-0012", "IMP-0012"}
    unsupported = {"EX-0010.03", "EX-0010.05", "DE-0007"}
    summary["expected_techniques_present"] = sorted(expected & techniques)
    summary["unsupported_techniques_present"] = sorted(unsupported & techniques)
    (OUTPUT / "verification.json").write_text(
        json.dumps({"summary": summary, "graph": graph}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if (graph.get("reachable") and expected <= techniques
                 and not unsupported & techniques and proc.returncode == 0) else 1


if __name__ == "__main__":
    raise SystemExit(main())
