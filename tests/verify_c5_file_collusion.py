"""Test the SPARTA DE-0012 shared-file branch independently of C5 inputs."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

from satval_rules.verify import xsb_program


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "tmp/c5_file_collusion"


def main() -> int:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    rules = (ROOT / "satval_rules_v2.P").read_text(encoding="utf-8")
    shared = [
        "compromisedSoftwareModule(sat_a,trigger)",
        "flow(write_signal,trigger,fifo)",
        "carries(write_signal,command)",
        "role(fifo,file_system)",
        "flow(read_signal,fifo,action)",
        "carries(read_signal,command)",
        "distinctUnit(trigger,action)",
    ]
    cases = [
        {"id": "c5_fifo_positive", "facts": shared + ["compromisedSoftwareModule(sat_a,action)"],
         "yes": ["evasionEffect(sat_a,component_collusion)"], "no": []},
        {"id": "c5_fifo_single_module", "facts": shared,
         "yes": [], "no": ["evasionEffect(sat_a,component_collusion)"]},
        {"id": "c5_fifo_not_file", "facts": [x for x in shared if x != "role(fifo,file_system)"]
         + ["compromisedSoftwareModule(sat_a,action)"],
         "yes": [], "no": ["evasionEffect(sat_a,component_collusion)"]},
        {"id": "c5_fifo_no_distinct", "facts": [x for x in shared if x != "distinctUnit(trigger,action)"]
         + ["compromisedSoftwareModule(sat_a,action)"],
         "yes": [], "no": ["evasionEffect(sat_a,component_collusion)"]},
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
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180,
    )
    log = result.stdout + "\n" + result.stderr
    (OUTPUT / "xsb.log").write_text(log, encoding="utf-8")
    pass_ids = set(re.findall(r"PASS:(c5_fifo_[a-z_]+):0", log))
    expected = {case["id"] for case in cases}
    print(f"C5 shared file rule: {len(pass_ids)}/{len(expected)} checks passed")
    return 0 if result.returncode == 0 and pass_ids == expected and not re.search(
        r"FAIL:|\+\+Error|Abort|Undefined predicate", log, re.I) else 1


if __name__ == "__main__":
    raise SystemExit(main())
