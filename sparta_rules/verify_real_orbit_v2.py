"""Build goal-specific XSB and MulVAL inputs from Orekit-produced static.P."""
from __future__ import annotations

import json
from pathlib import Path

from satval_rules.verify import xsb_program

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/01a230a3-292e-7120-9d10-c47b92441870/v2_real_orbit"
RULES = (ROOT / "satval_rules_v2.P").read_text(encoding="utf-8")
GOALS = [f"IMP-{number:04d}" for number in range(7, 15)]


def main() -> None:
    for goal in GOALS:
        mode = "pre_launch" if goal == "IMP-0012" else "operational"
        base = (OUT / f"{mode}.P").read_text(encoding="utf-8")
        evidence = json.loads((OUT / f"{mode}.evidence.json").read_text(encoding="utf-8"))
        if evidence["unresolved"]:
            raise AssertionError((goal, evidence["unresolved"]))
        facts = [line.removesuffix(".") for line in base.splitlines()
                 if line and not line.startswith("%") and not line.startswith("attackGoal(")]
        if not any(x.startswith("link(") and "rf_" in x for x in facts):
            raise AssertionError("RF calculation did not produce links")
        directory = OUT / "goals" / goal
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "static.P").write_text(base + f"attackGoal(impact(sat_main,'{goal}')).\n", encoding="utf-8")
        (directory / "static.evidence.json").write_text(json.dumps(evidence["facts"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        checks = {"id": goal.lower().replace("-", ""), "facts": facts,
                  "yes": [f"impact(sat_main,'{goal}')"], "no": []}
        (directory / "check.P").write_text(xsb_program(RULES, checks), encoding="utf-8")
    print(f"Prepared {len(GOALS)} goals from Orekit-produced static.P, without link fixtures")


if __name__ == "__main__":
    main()
