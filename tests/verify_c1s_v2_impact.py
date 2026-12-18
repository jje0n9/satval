"""Verify the C1-S project through the same UI compiler and static generator."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from satval_rules.verify import xsb_program
from sparta_rules.static_generator import generate_static


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/01a230a3-292e-7120-9d10-c47b92441870/c1s_flood_to_impact_review"
PROJECT = ROOT / "examples/projects/c1-s.satval-v2.json"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    js = (
        'import fs from "node:fs"; '
        'import {compileModel} from "./web/src/v2/model.js"; '
        'const model=JSON.parse(fs.readFileSync(process.argv[1],"utf8")).model; '
        'const {system,settings}=compileModel(model); '
        'console.log(JSON.stringify({system,settings}));'
    )
    compiled = subprocess.run(
        ["node", "--input-type=module", "-e", js, str(PROJECT)],
        cwd=ROOT, capture_output=True, text=True, check=True, encoding="utf-8",
    )
    inputs = json.loads(compiled.stdout)
    static = generate_static(inputs["system"], inputs["settings"])
    (OUT / "static.P").write_text(static.prolog(inputs["settings"]["goal"]), encoding="utf-8")
    facts = [f"{pred}({','.join(args)})" for pred, args in sorted(static.facts)]
    without_forward_system = json.loads(json.dumps(inputs["system"]))
    terminal = next(u for u in without_forward_system["units"]
                    if u["id"] == "subscriber_terminal")
    terminal["functions"] = [f for f in terminal["functions"] if f != "data_forward"]
    without_forward_static = generate_static(without_forward_system, inputs["settings"])
    without_forward_facts = [f"{pred}({','.join(args)})"
                             for pred, args in sorted(without_forward_static.facts)]
    rules = (ROOT / "satval_rules_v2.P").read_text(encoding="utf-8")
    cases = [
        ("c1s_project", facts,
         ["initialAccess(provider_network,user_segment)",
          "flooding(provider_network,dhcp_server)",
          "impact(subscriber_terminal,'IMP-0011')"],
         ["impact(ka_sat,'IMP-0011')"]),
        ("without_admission_response",
         [f for f in facts if not (f.startswith("carries(") and
                                   f.endswith(",network_admission)"))],
         ["flooding(provider_network,dhcp_server)"],
         ["impact(subscriber_terminal,'IMP-0011')"]),
        ("without_satellite_uplink",
         [f for f in facts if not (f.startswith("flow(terminal_ka_sat_uplink,")
                                   or f.startswith("flowKind(terminal_ka_sat_uplink,")
                                   or f.startswith("carries(terminal_ka_sat_uplink,"))],
         ["flooding(provider_network,dhcp_server)"],
         ["impact(subscriber_terminal,'IMP-0011')"]),
        ("without_terminal_forwarding",
         without_forward_facts,
         [], ["initialAccess(provider_network,user_segment)",
              "flooding(provider_network,dhcp_server)",
              "impact(subscriber_terminal,'IMP-0011')"]),
        ("without_entry", [f for f in facts if f != "entryPoint(customer_device)"],
         [], ["initialAccess(provider_network,user_segment)",
              "flooding(provider_network,dhcp_server)",
              "impact(subscriber_terminal,'IMP-0011')"]),
    ]
    reports = []
    for name, case_facts, yes, no in cases:
        case = {"id": name, "facts": case_facts, "yes": yes, "no": no}
        case_file = OUT / f"{name}.P"
        case_file.write_text(xsb_program(rules, case), encoding="utf-8")
        run_file = OUT / f"{name}.xsb"
        run_file.write_text("['/tmp/case.P'],run.\n", encoding="ascii")
        command = [
            "docker", "run", "--rm", "--network", "none", "--mount",
            f"type=bind,source={OUT.resolve()},target=/audit,readonly",
            "wilbercui/mulval", "bash", "-lc",
            f"cp /audit/{name}.P /tmp/case.P; /root/XSB/bin/xsb --quietload < /audit/{name}.xsb",
        ]
        result = subprocess.run(command, capture_output=True, text=True,
                                encoding="utf-8", errors="replace", timeout=90)
        log = result.stdout + "\n" + result.stderr
        (OUT / f"{name}.log").write_text(log, encoding="utf-8")
        failures = re.findall(r"FAIL:[^\r\n]+", log)
        passed = re.findall(rf"PASS:{name}:\d+", log)
        reports.append({"case": name, "passed": len(passed),
                        "expected": len(yes) + len(no), "failures": failures,
                        "returncode": result.returncode})
    report = {"static_facts": len(facts), "cases": reports,
              "passed": all(r["returncode"] == 0 and not r["failures"] and
                            r["passed"] == r["expected"] for r in reports)}
    (OUT / "verification.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
