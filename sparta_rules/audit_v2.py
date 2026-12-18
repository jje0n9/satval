"""Check catalog integrity and impact ancestry for the SPARTA v2 rules."""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

from satval_rules.inspect import inspect

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/01a230a3-292e-7120-9d10-c47b92441870"


def run():
    index = json.loads((ROOT / "workspace_data/sparta_audit_2026-11-05/official-index.json").read_text(encoding="utf-8"))
    rules = json.loads((OUT / "satval_v2_rule_catalog.json").read_text(encoding="utf-8"))
    program = (ROOT / "satval_rules_v2.P").read_text(encoding="utf-8")
    structural = inspect(program)
    active = {tech for tech, info in index.items() if "[DEPRECATED]" not in info["name"]}
    covered = {rule["tech"] for rule in rules if rule["tech"] != "HELPER"}
    bad = []
    for rule in rules:
        if rule["tech"] == "HELPER":
            continue
        prefix = rule["tech"].replace("-", " ").replace(".", " ") + " "
        if (not rule["label"].startswith(prefix)
                or re.fullmatch(r"[A-Za-z0-9 ]+", rule["label"]) is None
                or rule["quote"] not in index[rule["tech"]]["description"]
                or rule["url"] != index[rule["tech"]]["url"]):
            bad.append(rule["id"])
    relevant = {"impact"}
    ancestry_rules = set()
    changed = True
    while changed:
        changed = False
        for rule in rules:
            head = re.match(r"\w+", rule["head"]).group()
            if head in relevant and rule["id"] not in ancestry_rules:
                ancestry_rules.add(rule["id"])
                relevant.update(re.findall(r"\b([a-z]\w*)\(", rule["body"]))
                changed = True
    ancestry_tech = {rule["tech"] for rule in rules if rule["id"] in ancestry_rules and rule["tech"] != "HELPER"}
    report = {
        "active_techniques": len(active),
        "covered_techniques": len(covered),
        "missing_techniques": sorted(active - covered),
        "rule_count": len(rules),
        "bad_quote_url_or_description": bad,
        "structural_errors": {key: structural[key] for key in (
            "undeclared_signatures", "unproduced_dependencies", "unbound_head_variables",
            "structurally_unreachable_heads", "duplicate_clauses")},
        "impact_ancestry_techniques": len(ancestry_tech),
        "outside_impact_ancestry": sorted(active - ancestry_tech),
        "rule_confidence": dict(Counter(rule["confidence"] for rule in rules if rule["tech"] != "HELPER")),
    }
    (OUT / "v2_audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    run()
