"""Verify LM-0007 to IA-0007 against static.P generated from the C1-D web project."""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

from satval_rules.verify import xsb_program
from sparta_rules.static_generator import generate_static

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/01a230a3-292e-7120-9d10-c47b92441870/c1d_ground_verification"


def project_static() -> str:
    js = """
import {readFileSync} from 'node:fs';
import {compileModel} from './web/src/v2/model.js';
const project = JSON.parse(readFileSync('examples/projects/c1-d.satval-v2.json'));
console.log(JSON.stringify(compileModel(project.model)));
"""
    payload = json.loads(subprocess.check_output(
        ["node", "--input-type=module", "-e", js], cwd=ROOT,
        text=True, encoding="utf-8"))
    return generate_static(payload["system"], payload["settings"]).prolog(
        payload["settings"]["goal"])


def main() -> int:
    static = project_static()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "c1d.static.P").write_text(static, encoding="utf-8", newline="\n")
    facts = [line[:-1] for line in static.splitlines()
             if line and not line.startswith(("%", "attackGoal("))]
    required = {
        "entryPoint(turin_vpn)",
        "credentialScope(vpn_login,turin_vpn,login)",
        "initialControl(vpn_login,credential)",
        "groundSessionScope(vpn_login,turin_vpn,modem_management)",
        "flow(management_session,turin_vpn,modem_management)",
        "flow(modem_command,modem_management,customer_modem)",
        "carries(modem_command,command)",
    }
    if not required.issubset(facts):
        raise AssertionError(f"C1-D static.P is missing {required - set(facts)}")

    yes = ["authenticatedAt(vpn_login,turin_vpn)",
           "groundCredentialMove(turin_vpn,modem_management)",
           "groundLateralReach(turin_vpn,modem_management)",
           "groundFoothold(modem_management,customer_modem)"]
    no = ["lateralReach(turin,modem_management)",
          "groundFoothold(modem_management,turin)",
          "groundCommandAccess(modem_management,turin)",
          "attackerControls(_,exploit_tool)",
          "cyberCapability(_,exploit_tool)",
          "keyCapability(_)",
          "payloadStaged(_,_)",
          "impact(customer_modem,'IMP-0010')"]
    cases = [dict(id="c1d_actual_static", facts=facts, yes=yes, no=no)]
    for label, remove in [
        ("no_held_credential", "initialControl(vpn_login,credential)"),
        ("no_login_scope", "credentialScope(vpn_login,turin_vpn,login)"),
        ("no_session_scope", "groundSessionScope(vpn_login,turin_vpn,modem_management)"),
        ("no_management_flow", "flow(management_session,turin_vpn,modem_management)"),
    ]:
        cases.append(dict(id="c1d_" + label,
                          facts=[fact for fact in facts if fact != remove],
                          yes=[], no=yes[1:] + no))
    cases.append(dict(id="c1d_no_target_command_path",
                      facts=[fact for fact in facts if fact != "carries(modem_command,command)"],
                      yes=yes[:3], no=[yes[3]] + no))

    rules = (ROOT / "satval_rules_v2.P").read_text(encoding="utf-8")
    for case in cases:
        (OUT / f"{case['id']}.P").write_text(xsb_program(rules, case), encoding="utf-8")
        (OUT / f"{case['id']}.xsb").write_text(
            f"['/tmp/{case['id']}.P'],run.\n", encoding="ascii")
    (OUT / "cases.txt").write_text(
        "\n".join(case["id"] for case in cases) + "\n", encoding="ascii", newline="\n")
    shell = ('cp /audit/*.P /tmp/; while read name; do '
             '/root/XSB/bin/xsb --quietload < "/audit/$name.xsb"; '
             'done < /audit/cases.txt')
    result = subprocess.run(
        ["docker", "run", "--rm", "--network", "none", "--mount",
         f"type=bind,source={OUT.resolve()},target=/audit,readonly",
         "wilbercui/mulval", "bash", "-lc", shell],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90)
    log = result.stdout + "\n" + result.stderr
    (OUT / "xsb.log").write_text(log, encoding="utf-8")
    expected = sum(len(case["yes"]) + len(case["no"]) for case in cases)
    passed = log.count("PASS:")
    failures = [line for line in log.splitlines()
                if "FAIL:" in line or "++Error" in line or "Abort" in line]
    report = {"static_sha256": hashlib.sha256(static.encode()).hexdigest(),
              "cases": len(cases), "expected_assertions": expected,
              "passed_assertions": passed, "failures": failures,
              "returncode": result.returncode,
              "passed": result.returncode == 0 and passed == expected and not failures}
    (OUT / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
