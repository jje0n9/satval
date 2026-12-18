"""Check that PNT spoofing cannot treat a ship receiver as a spacecraft."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from satval_rules.verify import xsb_program


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "tmp/spoof_target_type"


def main() -> int:
    base = [line.removesuffix(".") for line in
            (ROOT / "tmp/c4_source_boundary/static.P").read_text(encoding="utf-8").splitlines()
            if line and not line.startswith("%")]
    cases = [
        {
            "id": "ship_receiver_rejected",
            "facts": base + ["link(sdr_pnt,vessel_gps,gnss_to_vessel,rf_signal)"],
            "yes": [],
            "no": ["spoofedInput(vessel,pnt)", "spoofedInput(vessel,trusted)",
                   "impact(vessel,'IMP-0010')"],
        },
        {
            "id": "spacecraft_receiver_accepted",
            "facts": base + [
                "flow(pnt_to_sat,gnss_source,sat_a_pnt)",
                "flowKind(pnt_to_sat,environment_signal)",
                "carries(pnt_to_sat,pnt)",
                "componentOf(sat_a_pnt,sat_a)",
                "role(sat_a_pnt,pnt_receiver)",
                "link(sdr_pnt,sat_a_pnt,pnt_to_sat,rf_signal)",
            ],
            "yes": ["spoofedInput(sat_a,pnt)", "spoofedInput(sat_a,trusted)",
                    "impact(sat_a,'IMP-0010')"],
            "no": [],
        },
    ]
    OUTPUT.mkdir(parents=True, exist_ok=True)
    rules = (ROOT / "satval_rules_v2.P").read_text(encoding="utf-8")
    for case in cases:
        (OUTPUT / f"{case['id']}.P").write_text(xsb_program(rules, case), encoding="utf-8")
        (OUTPUT / f"{case['id']}.xsb").write_text(
            f"['/tmp/{case['id']}.P'],run.\n", encoding="ascii")
    cmd = [
        "docker", "run", "--rm", "--network", "none", "--mount",
        f"type=bind,source={OUTPUT.resolve()},target=/audit,readonly",
        "wilbercui/mulval", "bash", "-lc",
        "cp /audit/*.P /tmp/; for id in ship_receiver_rejected spacecraft_receiver_accepted; "
        "do /root/XSB/bin/xsb --quietload < /audit/$id.xsb; done",
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                            errors="replace", timeout=180)
    log = result.stdout + "\n" + result.stderr
    (OUTPUT / "xsb.log").write_text(log, encoding="utf-8")
    passed = re.findall(r"PASS:(?:ship_receiver_rejected|spacecraft_receiver_accepted):\d+", log)
    failed = re.findall(r"FAIL:[^\r\n]+", log)
    expected = sum(len(c["yes"]) + len(c["no"]) for c in cases)
    report = {"checks": expected, "passed": len(passed), "failed": failed,
              "returncode": result.returncode}
    (OUTPUT / "verification.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if result.returncode == 0 and not failed and len(passed) == expected else 1


if __name__ == "__main__":
    raise SystemExit(main())
