"""Run the saved C5 project through the same v2 API path used by the web editor."""
from __future__ import annotations

import copy
import json
import subprocess
from pathlib import Path

from satval_web.v2 import Inputs, process


ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "examples/projects/c5-spychain-scenario5.satval-v2.json"
OUTPUT = ROOT / "tmp/c5_web_analysis"


def compile_project() -> dict:
    js = (
        'import fs from "node:fs"; '
        'import {compileModel} from "./web/src/v2/model.js"; '
        'const m=JSON.parse(fs.readFileSync(process.argv[1],"utf8")).model; '
        'console.log(JSON.stringify(compileModel(m)));'
    )
    return json.loads(subprocess.check_output(
        ["node", "--input-type=module", "-e", js, str(PROJECT)],
        cwd=ROOT, text=True, encoding="utf-8"))


def techniques(result: dict) -> set[str]:
    return {node.get("sparta_id") for node in result["graph"]["nodes"]
            if node["kind"] == "AND" and node.get("sparta_id")}


def main() -> int:
    compiled = compile_project()
    with_event = process(Inputs(**compiled), True)
    without = copy.deepcopy(compiled)
    without["settings"]["events"] = []
    without_event = process(Inputs(**without), True)
    without_feed = copy.deepcopy(compiled)
    without_feed["system"]["flows"] = [
        flow for flow in without_feed["system"]["flows"] if flow["id"] != "agent_radio"]
    without_feed_impact = process(Inputs(**without_feed), True)
    without_feed["settings"]["goal"] = {
        "target": "nos3_sat", "technique": "EXF-0003.02",
        "flow": "normal_downlink", "data_kind": "telemetry"}
    without_feed_capture = process(Inputs(**without_feed), True)
    expected = {"IA-0009.02", "IA-0001.02", "EX-0002", "DE-0012", "EXF-0003.02", "IMP-0011"}
    observed = techniques(with_event)
    event_free = techniques(without_event)
    report = {
        "goal": with_event["goal"],
        "reachable": with_event["graph"]["reachable"],
        "node_count": len(with_event["graph"]["nodes"]),
        "edge_count": len(with_event["graph"]["edges"]),
        "techniques": sorted(observed),
        "impact_priority_present": "priority" in with_event,
        "without_event_reachable": without_event["graph"]["reachable"],
        "without_event_techniques": sorted(event_free),
        "event_removal_drops_geofence_rule": "EX-0002" not in event_free,
        "without_malicious_feed_impact_reachable": without_feed_impact["graph"]["reachable"],
        "without_malicious_feed_direct_capture_reachable": without_feed_capture["graph"]["reachable"],
        "notes": with_event["notes"],
    }
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "verification.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (OUTPUT / "static.P").write_text(with_event["static"], encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if (with_event["graph"]["reachable"] and expected <= observed
                 and report["impact_priority_present"]
                 and report["event_removal_drops_geofence_rule"]
                 and not report["without_malicious_feed_impact_reachable"]
                 and report["without_malicious_feed_direct_capture_reachable"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
