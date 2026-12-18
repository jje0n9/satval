"""Check the C1-D RD-0003 -> RD-0004.02 -> EX-0010.02 chain in XSB."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from satval_rules.verify import xsb_program
from sparta_rules.verify_c1d_rd0003 import ROOT, VARIANT, compile_static

OUT = ROOT / "outputs/01a230a3-292e-7120-9d10-c47b92441870/c1d_wiper_chain_verification"


def main() -> int:
    static = compile_static(VARIANT)
    facts = [line[:-1] for line in static.splitlines()
             if line and not line.startswith(("%", "attackGoal("))]
    shared = [
        "groundLateralReach(turin_vpn,modem_management)",
        "groundFoothold(modem_management,customer_modem)",
    ]
    chain = [
        "cyberCapability(acidrain_payload,wiper)",
        "payloadStaged(customer_modem,modem_management,wiper)",
        "maliciousCodeEffect(customer_modem,wiper)",
        "impact(customer_modem,'IMP-0010')",
    ]
    cases = [
        {"id": "complete", "facts": facts, "yes": shared + chain, "no": []},
        {"id": "no_wiper", "facts": [f for f in facts if f != "initialControl(acidrain_payload,wiper)"],
         "yes": shared, "no": chain},
        {"id": "no_execution_function",
         "facts": [f for f in facts if f != "func(customer_modem,management_payload_execution)"],
         "yes": shared + chain[:2], "no": chain[2:]},
        {"id": "no_session_scope",
         "facts": [f for f in facts if f != "groundSessionScope(vpn_login,turin_vpn,modem_management)"],
         "yes": chain[:1], "no": shared + chain[1:]},
        {"id": "no_command_flow",
         "facts": [f for f in facts if f != "carries(modem_command,command)"],
         "yes": shared[:1] + chain[:1], "no": shared[1:] + chain[1:]},
    ]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "static.P").write_text(static, encoding="utf-8")
    rules = (ROOT / "satval_rules_v2.P").read_text(encoding="utf-8")
    for case in cases:
        (OUT / f"{case['id']}.P").write_text(xsb_program(rules, case), encoding="utf-8")
        (OUT / f"{case['id']}.xsb").write_bytes(
            f"['/tmp/{case['id']}.P'],run.\n".encode("ascii"))
    (OUT / "cases.txt").write_bytes(("\n".join(c["id"] for c in cases) + "\n").encode("ascii"))
    shell = ('cp /audit/*.P /tmp/; while read name; '
             'do /root/XSB/bin/xsb --quietload < "/audit/$name.xsb"; '
             'done < /audit/cases.txt')
    result = subprocess.run(
        ["docker", "run", "--rm", "--network", "none", "--mount",
         f"type=bind,source={OUT.resolve()},target=/audit,readonly",
         "wilbercui/mulval", "bash", "-lc", shell],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
    log = result.stdout + "\n" + result.stderr
    (OUT / "xsb.log").write_text(log, encoding="utf-8")
    expected = sum(len(c["yes"]) + len(c["no"]) for c in cases)
    passed = re.findall(r"\bPASS:([a-z_0-9]+):(\d+)", log)
    failures = [line for line in log.splitlines()
                if re.search(r"FAIL:|\+\+Error|Abort|Undefined predicate", line, re.I)]
    report = {
        "cases": [{"id": c["id"], "yes": c["yes"], "no": c["no"]} for c in cases],
        "expected_assertions": expected,
        "passed_assertions": len(passed),
        "failures": failures,
        "returncode": result.returncode,
    }
    report["passed"] = result.returncode == 0 and len(passed) == expected and not failures
    (OUT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
