"""Check C5 source facts against current v2 rules without adding case-specific rules."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from types import SimpleNamespace

from satval_rules.verify import xsb_program
from satval_web.v2 import mission_contacts
from sparta_rules.static_generator import generate_static


ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "examples/projects/c5-spychain-scenario5.satval-v2.json"
OUTPUT = ROOT / "tmp/c5_source_boundary"


def main() -> int:
    js = (
        'import fs from "node:fs"; '
        'import {compileModel} from "./web/src/v2/model.js"; '
        'const m=JSON.parse(fs.readFileSync(process.argv[1],"utf8")).model; '
        'console.log(JSON.stringify(compileModel(m)));'
    )
    compiled = json.loads(subprocess.check_output(
        ["node", "--input-type=module", "-e", js, str(PROJECT)],
        cwd=ROOT, text=True, encoding="utf-8",
    ))
    OUTPUT.mkdir(parents=True, exist_ok=True)
    calculations, notes = mission_contacts(SimpleNamespace(**compiled), OUTPUT)
    facts = generate_static(compiled["system"], compiled["settings"], calculations)
    (OUTPUT / "static.P").write_text(facts.prolog(), encoding="utf-8")
    assert compiled["settings"]["goal"] == {
        "target": "nos3_sat", "technique": "IMP-0011"}
    assert compiled["settings"]["initial_modes"] == {"nos3_sat": "pre_launch"}
    assert len(calculations["links"]) == 1
    assert len(calculations["attacker_links"]) == 1
    assert facts.has("flow", "trigger_write", "trigger_agent", "fifo")
    assert facts.has("flow", "fifo_read", "fifo", "attack_agent")
    assert facts.has("distinctUnit", "trigger_agent", "attack_agent")
    assert facts.has("scenarioEvent", "nos3_sat", "geofence_trigger")
    assert not any(pred == "initialKnowledge" for pred, _args in facts.facts)
    assert facts.has("link", "onboard_radio", "cosmos_receiver", "normal_downlink", "rf_frame")
    case = {
        "id": "c5_source_boundary",
        "facts": [f"{pred}({','.join(args)})" for pred, args in sorted(facts.facts)],
        "yes": [
            "attackerControls(adversary_receiver,rf_receiver)",
            "infrastructureReady(adversary_receiver,rf_receiver)",
            "initialMode(nos3_sat,pre_launch)",
            "scenarioEvent(nos3_sat,geofence_trigger)",
            "flow(normal_downlink,onboard_radio,cosmos_receiver)",
            "link(onboard_radio,cosmos_receiver,normal_downlink,rf_frame)",
            "link(onboard_radio,adversary_receiver,normal_downlink,rf_frame)",
            "observedDownlink(nos3_sat,normal_downlink)",
            "capturedTraffic(nos3_sat,normal_downlink,telemetry)",
            "supplierAccess(supplier_access,cots_supplier,trigger_agent)",
            "supplierAccess(supplier_access,cots_supplier,attack_agent)",
            "distinctUnit(trigger_agent,attack_agent)",
            "initialAccess(nos3_sat,vendor)",
            "compromisedSoftwareModule(nos3_sat,trigger_agent)",
            "compromisedSoftwareModule(nos3_sat,attack_agent)",
            "malwareInstalled(nos3_sat)",
            "timedExecution(nos3_sat,geofence)",
            "evasionEffect(nos3_sat,component_collusion)",
            "impact(nos3_sat,'IMP-0011')",
        ],
        "no": [
            "knowledge(nos3_sat,software_design)",
            "knowledge(nos3_sat,data_bus_design)",
            "designKnowledge(nos3_sat)",
            "supplyChainPoisoned(nos3_sat,update_package)",
            "persistentAccess(nos3_sat,hardware_backdoor)",
            "maliciousCodeEffect(nos3_sat,rootkit)",
            "maliciousCodeEffect(nos3_sat,process_injection)",
        ],
    }
    rules = (ROOT / "satval_rules_v2.P").read_text(encoding="utf-8")
    (OUTPUT / "case.P").write_text(xsb_program(rules, case), encoding="utf-8")
    (OUTPUT / "case.xsb").write_text("['/tmp/case.P'],run.\n", encoding="ascii")
    cmd = [
        "docker", "run", "--rm", "--network", "none", "--mount",
        f"type=bind,source={OUTPUT.resolve()},target=/audit,readonly",
        "wilbercui/mulval", "bash", "-lc",
        "cp /audit/case.P /tmp/case.P && /root/XSB/bin/xsb --quietload < /audit/case.xsb",
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                            errors="replace", timeout=180)
    log = result.stdout + "\n" + result.stderr
    (OUTPUT / "xsb.log").write_text(log, encoding="utf-8")
    passed = re.findall(r"PASS:c5_source_boundary:\d+", log)
    failed = re.findall(r"FAIL:[^\r\n]+", log)
    report = {
        "project": str(PROJECT.relative_to(ROOT)),
        "facts": len(facts.facts),
        "mission_links": len(calculations["links"]),
        "attacker_links": len(calculations["attacker_links"]),
        "checks": len(case["yes"]) + len(case["no"]),
        "passed": len(passed),
        "failed": failed,
        "returncode": result.returncode,
        "notes": notes,
    }
    (OUTPUT / "verification.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not failed and result.returncode == 0 and report["checks"] == len(passed) else 1


if __name__ == "__main__":
    raise SystemExit(main())
