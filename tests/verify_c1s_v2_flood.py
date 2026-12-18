"""Check the saved C1-S static input against the reviewed v2 rules with XSB."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from satval_rules.verify import xsb_program


ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "outputs/01a230a3-292e-7120-9d10-c47b92441870"
STATIC = BASE / "c1s_user_request_review/static.P"
OUT = BASE / "c1s_parent_flood_review"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    facts = [line.strip()[:-1] for line in STATIC.read_text(encoding="utf-8").splitlines()
             if line.strip().endswith(".") and not line.strip().startswith(("%", "attackGoal("))]
    case = {
        "id": "c1s_actual_static",
        "facts": facts,
        "yes": ["initialAccess(provider_network,user_segment)",
                "flooding(provider_network,dhcp_server)"],
        "no": ["flooding(provider_network,dhcp_relay)",
               "impact(subscriber_terminal,'IMP-0011')"],
    }
    rules = (ROOT / "satval_rules_v2.P").read_text(encoding="utf-8")
    (OUT / "case.P").write_text(xsb_program(rules, case), encoding="utf-8")
    (OUT / "case.xsb").write_text("['/tmp/case.P'],run.\n", encoding="ascii")
    command = ["docker", "run", "--rm", "--network", "none", "--mount",
               f"type=bind,source={OUT.resolve()},target=/audit,readonly",
               "wilbercui/mulval", "bash", "-lc",
               "cp /audit/case.P /tmp/case.P; /root/XSB/bin/xsb --quietload < /audit/case.xsb"]
    result = subprocess.run(command, capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=90)
    log = result.stdout + "\n" + result.stderr
    (OUT / "xsb.log").write_text(log, encoding="utf-8")
    passed = re.findall(r"PASS:c1s_actual_static:\d+", log)
    failures = re.findall(r"FAIL:[^\r\n]+", log)
    report = {
        "static_facts": len(facts),
        "expected_positive": case["yes"],
        "expected_negative": case["no"],
        "passed_assertions": len(passed),
        "expected_assertions": len(case["yes"]) + len(case["no"]),
        "failures": failures,
        "xsb_returncode": result.returncode,
    }
    report["passed"] = result.returncode == 0 and not failures and (
        report["passed_assertions"] == report["expected_assertions"])
    (OUT / "verification.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
