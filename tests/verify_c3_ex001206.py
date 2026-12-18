"""Check the C3 bus-to-payload-data branch against the real web model."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from satval_rules.verify import xsb_program
from sparta_rules.static_generator import generate_static


ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "examples/projects/c3-opsat-evidence.satval-v2.json"
OUT = ROOT / "tmp/c3_ex001206_validation"


def compiled_facts() -> set[str]:
    js = (
        'import fs from "node:fs"; '
        'import {compileModel} from "./web/src/v2/model.js"; '
        'const m=JSON.parse(fs.readFileSync(process.argv[1],"utf8")).model; '
        'console.log(JSON.stringify(compileModel(m)));'
    )
    result = subprocess.run(
        ["node", "--input-type=module", "-e", js, str(PROJECT)],
        cwd=ROOT, capture_output=True, text=True, check=True, encoding="utf-8",
    )
    inputs = json.loads(result.stdout)
    static = generate_static(inputs["system"], inputs["settings"])
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "static.P").write_text(static.prolog(inputs["settings"]["goal"]), encoding="utf-8")
    return {f"{pred}({','.join(args)})" for pred, args in static.facts}


def main() -> int:
    facts = compiled_facts()
    rules = (ROOT / "satval_rules_v2.P").read_text(encoding="utf-8")
    result = "onboardValueChanged(opsat,payload_data)"
    impact = "impact(opsat,'IMP-0010')"
    cases = [
        ("baseline", facts,
         ["codeExecutionAt(opsat,payload_software)",
          "codeExecution(opsat,operating_system)",
          "lateralReach(opsat,supervisor)",
          "writableUnit(opsat,supervisor)", result, impact], []),
        ("no_processor_bus", facts - {"flow(can_supervisor,payload_software,supervisor)"},
         [], ["lateralReach(opsat,supervisor)", result]),
        ("segregated_processor_bus",
         facts - {"flowProtection(can_supervisor,partition_isolation,not_used)"},
         [], ["lateralReach(opsat,supervisor)", result]),
        ("no_processor_patch", facts - {"func(supervisor,flight_binary_patch)"},
         [], ["writableUnit(opsat,supervisor)", result]),
        ("not_sensor_processor", facts - {"role(supervisor,sensor_processor)"},
         ["writableUnit(opsat,supervisor)"], [result]),
        ("no_camera_input", facts - {"flow(camera_data,camera,supervisor)"},
         ["writableUnit(opsat,supervisor)"], [result]),
        ("no_science_data", facts - {"carries(camera_data,payload_science)"},
         ["writableUnit(opsat,supervisor)"], [result]),
        ("no_os_command", facts - {"carries(can_message,command)"},
         ["lateralReach(opsat,supervisor)"],
         ["codeExecution(opsat,operating_system)", "writableUnit(opsat,supervisor)", result]),
        ("wrong_bus_source",
         facts - {"flow(can_supervisor,payload_software,supervisor)"} |
         {"componentOf(other_app,opsat)", "flow(can_supervisor,other_app,supervisor)"},
         [], ["lateralReach(opsat,supervisor)", result]),
        ("wrong_payload_satellite",
         facts - {"componentOf(camera,opsat)"} |
         {"asset(other_sat,satellite)", "componentOf(camera,other_sat)"},
         ["writableUnit(opsat,supervisor)"], [result]),
    ]
    generic = {
        "asset(sat_x,satellite)", "codeExecutionAt(sat_x,app_x)",
        "codeExecution(sat_x,operating_system)", "componentOf(app_x,sat_x)",
        "flow(bus_x,app_x,processor_x)", "carries(bus_x,bus_frame)",
        "flowProtection(bus_x,partition_isolation,not_used)",
        "componentOf(processor_x,sat_x)", "func(processor_x,flight_binary_patch)",
        "role(processor_x,sensor_processor)",
        "flow(science_x,payload_x,processor_x)", "carries(science_x,payload_science)",
        "componentOf(payload_x,sat_x)", "role(payload_x,payload)",
    }
    cases.append(("renamed_satellite", generic,
                  ["lateralReach(sat_x,processor_x)", "writableUnit(sat_x,processor_x)",
                   "onboardValueChanged(sat_x,payload_data)"], []))
    expected = sum(len(yes) + len(no) for _, _, yes, no in cases)
    names = []
    for name, case_facts, yes, no in cases:
        names.append(name)
        (OUT / f"{name}.P").write_text(xsb_program(rules, {
            "id": name, "facts": sorted(case_facts), "yes": yes, "no": no,
        }), encoding="utf-8")
        (OUT / f"{name}.xsb").write_text("['/tmp/case.P'],run.\n", encoding="ascii")
    shell = (
        "for name in " + " ".join(names) + "; do "
        "cp /audit/$name.P /tmp/case.P; "
        "/root/XSB/bin/xsb --quietload < /audit/$name.xsb; done"
    )
    result_run = subprocess.run([
        "docker", "run", "--rm", "--network", "none", "--mount",
        f"type=bind,source={OUT.resolve()},target=/audit,readonly",
        "wilbercui/mulval", "bash", "-lc", shell,
    ], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
    log = result_run.stdout + "\n" + result_run.stderr
    (OUT / "xsb.log").write_text(log, encoding="utf-8")
    passed = re.findall(r"PASS:[a-z_]+:\d+", log)
    failed = re.findall(r"FAIL:[^\r\n]+", log)
    report = {"static_facts": len(facts), "cases": len(cases),
              "passed": len(passed), "expected": expected,
              "failed": failed, "returncode": result_run.returncode}
    (OUT / "verification.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if result_run.returncode == 0 and not failed and len(passed) == expected else 1


if __name__ == "__main__":
    raise SystemExit(main())
