"""Check the generic supplier-insider branch and its missing-condition boundaries."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

from satval_rules.verify import xsb_program


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "tmp/c5_supplier_access"


def main() -> int:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    rules = (ROOT / "satval_rules_v2.P").read_text(encoding="utf-8")
    common = [
        "componentOf(trigger,sat_a)",
        "componentOf(action,sat_a)",
        "role(trigger,software_module)",
        "role(action,software_module)",
        "flow(write_signal,trigger,fifo)",
        "carries(write_signal,command)",
        "role(fifo,file_system)",
        "flow(read_signal,fifo,action)",
        "carries(read_signal,command)",
        "distinctUnit(trigger,action)",
    ]
    access = [
        "attackerControls(insider,supplier_insider)",
        "supplierAccess(insider,supplier_a,trigger)",
        "supplierAccess(insider,supplier_a,action)",
    ]
    cases = [
        {"id": "c5_supplier_full", "facts": common + access + ["initialMode(sat_a,pre_launch)"],
         "yes": ["initialAccess(sat_a,vendor)", "compromisedSoftwareModule(sat_a,trigger)",
                 "compromisedSoftwareModule(sat_a,action)", "malwareInstalled(sat_a)",
                 "evasionEffect(sat_a,component_collusion)"], "no": []},
        {"id": "c5_supplier_no_access", "facts": common + ["initialMode(sat_a,pre_launch)"],
         "yes": [], "no": ["initialAccess(sat_a,vendor)",
                           "compromisedSoftwareModule(sat_a,trigger)"]},
        {"id": "c5_supplier_no_mode", "facts": common + access,
         "yes": ["initialAccess(sat_a,vendor)"],
         "no": ["compromisedSoftwareModule(sat_a,trigger)", "malwareInstalled(sat_a)"]},
        {"id": "c5_supplier_one_module", "facts": common + access[:2] +
         ["initialMode(sat_a,pre_launch)"],
         "yes": ["compromisedSoftwareModule(sat_a,trigger)"],
         "no": ["compromisedSoftwareModule(sat_a,action)",
                "evasionEffect(sat_a,component_collusion)"]},
    ]
    for case in cases:
        (OUTPUT / f"{case['id']}.P").write_text(xsb_program(rules, case), encoding="utf-8")
        (OUTPUT / f"{case['id']}.xsb").write_text(
            f"['/tmp/{case['id']}.P'],run.\n", encoding="ascii")
    script = "cp /audit/*.P /tmp/; " + " ".join(
        f"/root/XSB/bin/xsb --quietload < /audit/{case['id']}.xsb;" for case in cases)
    result = subprocess.run(
        ["docker", "run", "--rm", "--network", "none", "--mount",
         f"type=bind,source={OUTPUT.resolve()},target=/audit,readonly",
         "wilbercui/mulval", "bash", "-lc", script],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
    log = result.stdout + "\n" + result.stderr
    (OUTPUT / "xsb.log").write_text(log, encoding="utf-8")
    passed = re.findall(r"PASS:c5_supplier_[a-z_]+:\d+", log)
    failed = re.findall(r"FAIL:[^\r\n]+", log)
    total = sum(len(case["yes"]) + len(case["no"]) for case in cases)
    print(f"C5 supplier branch: {len(passed)}/{total} checks passed; failures: {failed}")
    return 0 if result.returncode == 0 and len(passed) == total and not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
