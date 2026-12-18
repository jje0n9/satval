"""Check sampled RF contact order for selected MulVAL proof branches.

link/4 remains an opportunity within the analysis horizon, not an event time.
The proof audit checks explicit causal order without adding time nodes to the
MulVAL graph.  A new proof containing multiple RF contacts is review-required
unless its ordering relation is registered here.
"""
from __future__ import annotations

import argparse
from datetime import datetime
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "outputs/01a230a3-292e-7120-9d10-c47b92441870/v2_real_orbit"


def ordered_pair(before: list[str], after: list[str]) -> tuple[str, str] | None:
    """Return one strictly ordered pair; equal samples do not prove sequencing."""
    first = sorted(datetime.fromisoformat(value) for value in before)
    second = sorted(datetime.fromisoformat(value) for value in after)
    for earlier in first:
        for later in second:
            if earlier < later:
                return earlier.isoformat(), later.isoformat()
    return None


def rf_samples(fact: str, evidence: dict[str, list[dict]]) -> list[str]:
    sources = evidence.get(fact + ".", [])
    if not sources:
        raise AssertionError(f"No evidence for {fact}")
    capability = fact.rsplit(",", 1)[-1].rstrip(")")
    field = "frame_samples_utc" if capability == "rf_frame" else "signal_samples_utc"
    samples = []
    for source in sources:
        if source.get("engine") != "SatVAL":
            raise AssertionError(f"Contact did not come from SatVAL: {fact}")
        samples.extend(source.get("contact_samples_utc", source.get(field, [])))
    if not samples:
        raise AssertionError(f"No sampled contact for {fact}")
    return sorted(set(samples))


def _link(rule: dict) -> str:
    matches = [atom for atom in rule["preconditions"]
               if atom.startswith("link(") and atom.endswith((",rf_frame)", ",rf_signal)"))]
    if len(matches) != 1:
        raise AssertionError((rule["rule_id"], matches))
    return matches[0]


def audit(base: Path) -> dict:
    rows = []
    for directory in sorted((base / "goals").glob("IMP-*")):
        proof = json.loads((directory / "proof.json").read_text(encoding="utf-8"))
        evidence_list = json.loads((directory / "static.evidence.json").read_text(encoding="utf-8"))
        evidence = {item["fact"]: item["sources"] for item in evidence_list}
        rf_facts = sorted({item["fact"] for item in proof["leaf_sources"]
                           if item["fact"].startswith("link(") and
                           item["fact"].endswith((",rf_frame)", ",rf_signal)"))})
        sample_counts = {fact: len(rf_samples(fact, evidence)) for fact in rf_facts}
        checks = []
        ordered_facts = set()
        # V2-0021 captures the downlink result of a submitted replay.  The
        # two RF leaves come from separate producer rules, so Prolog's AND
        # alone cannot express their temporal order.
        if any(rule["rule_id"] == "V2-0021" for rule in proof["rules"]):
            submitted = next(rule for rule in proof["rules"]
                             if rule["result"].startswith("replayExportSubmitted("))
            observed = next(rule for rule in proof["rules"]
                            if rule["result"].startswith("observedDownlink("))
            before_fact, after_fact = _link(submitted), _link(observed)
            ordered_facts.update((before_fact, after_fact))
            pair = ordered_pair(rf_samples(before_fact, evidence), rf_samples(after_fact, evidence))
            checks.append({"rule_id": "V2-0021", "relation": "replay_submit_before_result_downlink",
                           "before_fact": before_fact, "after_fact": after_fact,
                           "ordered_samples_utc": pair, "passed": pair is not None})
        reviewed = len(rf_facts) <= 1 or (bool(checks) and set(rf_facts) == ordered_facts)
        passed = reviewed and all(check["passed"] for check in checks)
        rows.append({"goal": proof["goal"], "rf_contact_facts": rf_facts,
                     "sample_counts": sample_counts, "order_checks": checks,
                     "status": "passed" if passed else "requires_temporal_review"})
    if not rows:
        raise ValueError(f"No IMP proof directories in {base / 'goals'}")
    report = {"semantics": "link/4 means at least one compatible contact in the analysis horizon",
              "graph_timing": "time is not a MulVAL argument; ordered multi-contact effects require a post-proof check",
              "scope": "one selected proof branch per IMP in the supplied graph directory",
              "goals_checked": len(rows), "goals_passed": sum(row["status"] == "passed" for row in rows),
              "registered_order_rules": ["V2-0021"], "rows": rows}
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Check RF contact order in selected MulVAL proofs")
    parser.add_argument("--base", type=Path, default=BASE,
                        help="Directory with goals/IMP-*/proof.json and static.evidence.json")
    args = parser.parse_args()
    report = audit(args.base)
    (args.base / "temporal_proof_audit.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Checked {report['goals_checked']} IMP proofs; {report['goals_passed']} passed")
    return 0 if report["goals_passed"] == report["goals_checked"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
