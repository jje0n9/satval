"""Check that C5 collusion is an actual parent of the downlink capture graph."""
from __future__ import annotations

import csv
import json
import subprocess
from pathlib import Path

from satval_web.v2 import IMAGE, Inputs, RULES, inputs
from sparta_rules.static_generator import goal_term


ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "examples/projects/c5-spychain-scenario5.satval-v2.json"
OUTPUT = ROOT / "tmp/c5_exfil_chain"


def main() -> int:
    js = (
        'import fs from "node:fs"; '
        'import {compileModel} from "./web/src/v2/model.js"; '
        'const m=JSON.parse(fs.readFileSync(process.argv[1],"utf8")).model; '
        'm.scenario.goal="EXF-0003.02"; '
        'console.log(JSON.stringify(compileModel(m)));'
    )
    compiled = json.loads(subprocess.check_output(
        ["node", "--input-type=module", "-e", js, str(PROJECT)],
        cwd=ROOT, text=True, encoding="utf-8"))
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for name in ("VERTICES.CSV", "ARCS.CSV"):
        (OUTPUT / name).unlink(missing_ok=True)
    static, facts, notes, _ = inputs(Inputs(**compiled), OUTPUT)
    goal = goal_term(compiled["settings"]["goal"])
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
    vertices = []
    if (OUTPUT / "VERTICES.CSV").exists():
        with (OUTPUT / "VERTICES.CSV").open(encoding="utf-8", newline="") as stream:
            vertices = list(csv.reader(stream))
    labels = [row[1] for row in vertices if len(row) > 2 and row[2] == "AND"]
    report = {
        "goal": goal,
        "docker_returncode": proc.returncode,
        "node_count": len(vertices),
        "collusion_branch_present": any("DE 0012 Coordinate Through Shared File" in label for label in labels),
        "triggered_collusion_present": any("DE 0012 Trigger Shared File Collusion" in label for label in labels),
        "geofence_execution_present": any("EX 0002 Execute On Geofence" in label for label in labels),
        "collusion_capture_present": any("EXF 0003 02 Capture Colluding Module Downlink" in label for label in labels),
        "direct_capture_present": any("EXF 0003 02 Capture Downlink Data" in label for label in labels),
        "notes": notes,
    }
    (OUTPUT / "verification.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if (proc.returncode == 0 and report["collusion_branch_present"]
                 and report["triggered_collusion_present"] and report["geofence_execution_present"]
                 and report["collusion_capture_present"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
