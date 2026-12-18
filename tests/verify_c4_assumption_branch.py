"""Probe one explicit C4 modeling assumption without changing the source project."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from satval_rules.verify import xsb_program


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "tmp/c4_assumption_branch"


def main() -> int:
    source_facts = (ROOT / "tmp/c4_source_boundary/static.P").read_text(encoding="utf-8")
    facts = [line.removesuffix(".") for line in source_facts.splitlines()
             if line and not line.startswith("%")]
    # The article mentions cyber tools for ground-station compromise, without
    # specifying a particular exploit. This fixture makes that interpretation
    # explicit and tests only the existing general RD-0003 rule.
    facts.append("initialControl(assumed_ground_tool,exploit_tool)")
    case = {
        "id": "c4_assumed_ground_tool",
        "facts": facts,
        "yes": [
            "attackerControls(assumed_ground_tool,exploit_tool)",
            "cyberCapability(assumed_ground_tool,exploit_tool)",
        ],
        "no": [
            "knowledge(sat_a,active_rf_response)",
            "initialAccess(_,_)",
            "spoofedInput(_,_)",
            "impact(_,_)",
        ],
    }
    OUTPUT.mkdir(parents=True, exist_ok=True)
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
    passed = re.findall(r"PASS:c4_assumed_ground_tool:\d+", log)
    failed = re.findall(r"FAIL:[^\r\n]+", log)
    report = {"assumption": "initialControl(assumed_ground_tool,exploit_tool)",
              "checks": len(case["yes"]) + len(case["no"]), "passed": len(passed),
              "failed": failed, "returncode": result.returncode}
    (OUTPUT / "verification.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if result.returncode == 0 and not failed and len(passed) == report["checks"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
