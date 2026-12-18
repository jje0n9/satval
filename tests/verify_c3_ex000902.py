"""Verify the generic EX-0009.01 to EX-0009.02 management-service branch."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from satval_rules.verify import xsb_program
from sparta_rules.static_generator import generate_static


ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "examples/projects/c3-opsat-evidence.satval-v2.json"
OUT = ROOT / "tmp/c3_ex000902_validation"
FLIGHT = "codeExecutionAt(opsat,payload_software)"
OS = "codeExecution(opsat,operating_system)"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    js = (
        'import fs from "node:fs"; '
        'import {compileModel} from "./web/src/v2/model.js"; '
        'const m=JSON.parse(fs.readFileSync(process.argv[1],"utf8")).model; '
        'console.log(JSON.stringify(compileModel(m)));'
    )
    compiled = subprocess.run(
        ["node", "--input-type=module", "-e", js, str(PROJECT)],
        cwd=ROOT, capture_output=True, text=True, check=True, encoding="utf-8",
    )
    inputs = json.loads(compiled.stdout)
    static = generate_static(inputs["system"], inputs["settings"])
    (OUT / "static.P").write_text(static.prolog(inputs["settings"]["goal"]), encoding="utf-8")
    facts = {f"{pred}({','.join(args)})" for pred, args in static.facts}
    rules = (ROOT / "satval_rules_v2.P").read_text(encoding="utf-8")

    cases = [
        ("baseline", facts,
         [FLIGHT, "codeExecution(opsat,flight_software)",
          "codeExecution(opsat,onboard)", OS], []),
        ("no_execution_function",
         facts - {"func(bus_peer,management_payload_execution)"}, [FLIGHT], [OS]),
        ("no_os_role", facts - {"role(bus_peer,operating_system)"}, [FLIGHT], [OS]),
        ("segregated_bus",
         facts - {"flowProtection(can_message,partition_isolation,not_used)"},
         [FLIGHT], [OS]),
        ("no_command", facts - {"carries(can_message,command)"}, [FLIGHT], [OS]),
        ("no_command_flow",
         facts - {"flow(can_message,payload_software,bus_peer)"}, [FLIGHT], [OS]),
        ("other_service_satellite",
         facts - {"componentOf(bus_peer,opsat)"} |
         {"asset(other_sat,satellite)", "componentOf(bus_peer,other_sat)"},
         [FLIGHT], [OS]),
        ("different_application",
         facts - {"flow(can_message,payload_software,bus_peer)"} |
         {"componentOf(other_app,opsat)", "role(other_app,flight_software)",
          "flow(can_message,other_app,bus_peer)"}, [FLIGHT], [OS]),
        ("no_flight_exploit",
         facts - {"initialControl(prepared_exploit,exploit_tool)"}, [], [FLIGHT, OS]),
        ("existing_command_input_branch", {
            "asset(old_sat,satellite)", "initialAccess(old_sat,rogue_entity)",
            "initialControl(old_tool,exploit_tool)",
            "toolTargetRole(old_tool,flight_software)",
            "componentOf(old_fsw,old_sat)", "role(old_fsw,flight_software)",
            "flow(old_input,old_source,old_fsw)", "carries(old_input,command)",
        }, ["codeExecutionAt(old_sat,old_fsw)",
            "codeExecution(old_sat,flight_software)"], []),
        ("existing_update_branch", {
            "asset(old_sat,satellite)", "initialAccess(old_sat,hosted_payload)",
            "supplyChainPoisoned(old_sat,update_package)",
            "initialControl(old_tool,exploit_tool)",
            "toolTargetRole(old_tool,flight_software)",
            "componentOf(old_payload,old_sat)", "role(old_payload,payload)",
            "flow(old_update,old_payload,old_fsw)",
            "carries(old_update,update_package)",
            "componentOf(old_fsw,old_sat)", "role(old_fsw,flight_software)",
            "func(old_fsw,software_package_load)",
        }, ["codeExecutionAt(old_sat,old_fsw)",
            "codeExecution(old_sat,flight_software)"], []),
        ("generic_os_management_service", {
            "asset(other_sat,satellite)",
            "initialAccess(other_sat,rogue_entity)",
            "initialControl(other_tool,exploit_tool)",
            "toolTargetRole(other_tool,flight_software)",
            "componentOf(other_fsw,other_sat)", "role(other_fsw,flight_software)",
            "flow(other_input,entry,other_fsw)", "carries(other_input,command)",
            "flow(other_bus,other_fsw,other_os)", "carries(other_bus,command)",
            "flowProtection(other_bus,partition_isolation,not_used)",
            "componentOf(other_os,other_sat)", "role(other_os,operating_system)",
            "func(other_os,management_payload_execution)",
        }, ["codeExecutionAt(other_sat,other_fsw)",
            "codeExecution(other_sat,operating_system)"], []),
    ]
    expected = 0
    names = []
    for name, case_facts, yes, no in cases:
        names.append(name)
        expected += len(yes) + len(no)
        (OUT / f"{name}.P").write_text(xsb_program(rules, {
            "id": name, "facts": sorted(case_facts), "yes": yes, "no": no,
        }), encoding="utf-8")
        (OUT / f"{name}.xsb").write_text("['/tmp/case.P'],run.\n", encoding="ascii")
    shell = (
        "for name in " + " ".join(names) + "; do "
        "cp /audit/$name.P /tmp/case.P; "
        "/root/XSB/bin/xsb --quietload < /audit/$name.xsb; done"
    )
    command = [
        "docker", "run", "--rm", "--network", "none", "--mount",
        f"type=bind,source={OUT.resolve()},target=/audit,readonly",
        "wilbercui/mulval", "bash", "-lc", shell,
    ]
    result = subprocess.run(command, capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=180)
    log = result.stdout + "\n" + result.stderr
    (OUT / "xsb.log").write_text(log, encoding="utf-8")
    passed = re.findall(r"PASS:[a-z_]+:\d+", log)
    failed = re.findall(r"FAIL:[^\r\n]+", log)
    report = {
        "static_facts": len(facts), "cases": len(cases),
        "passed": len(passed), "expected": expected,
        "failed": failed, "returncode": result.returncode,
    }
    (OUT / "verification.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if result.returncode == 0 and not failed and len(passed) == expected else 1


if __name__ == "__main__":
    raise SystemExit(main())
