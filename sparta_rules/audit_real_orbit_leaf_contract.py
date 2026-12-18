"""Check every selected IMP proof leaf against an input or SatVAL producer."""
from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
import re

from sparta_rules.audit_v2_ui_contract import SOURCE, _field
from sparta_rules.trace_graph_v2 import atom_parts

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "outputs/01a230a3-292e-7120-9d10-c47b92441870/v2_real_orbit"
SCHEMA = ROOT / "sparta_rules/v2_property_schema.json"


def main() -> None:
    graphs = json.loads((BASE / "graph_summary.json").read_text(encoding="utf-8"))
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    system = json.loads((BASE / "system.json").read_text(encoding="utf-8"))
    units = {row["id"]: row for row in system["units"]}
    flows = {row["id"]: row for row in system["flows"]}
    assets = {row["id"]: row for row in system["assets"]}
    stencil_names = {row["stencil"] for row in schema["stencils"]}
    assert all(row["stencil"] in stencil_names for row in units.values())
    assert all(row["stencil"] in stencil_names for row in flows.values())
    rows = []
    temporal = []
    for graph in graphs:
        goal = graph["goal"]
        settings_file = "settings_pre_launch.json" if goal == "IMP-0012" else "settings_operational.json"
        settings = json.loads((BASE / settings_file).read_text(encoding="utf-8"))
        assert graph["all_proof_leaves_in_static"] and not graph["uses_contact_fixture"]
        rf_contacts = []
        for leaf in graph["leaf_sources"]:
            pred, args = atom_parts(leaf["fact"])
            if pred not in SOURCE:
                raise AssertionError((goal, pred))
            field = _field(pred, args)
            for source in leaf["sources"]:
                if "fixture" in source:
                    raise AssertionError((goal, leaf["fact"], "fixture contact"))
                if source.get("input") == "system.assets":
                    assert args[0] in assets
                    producer = "DFD asset"
                elif source.get("input") == "system.units":
                    assert source["id"] in units
                    producer = "DFD unit property"
                    if pred == "func":
                        assert args[1] in schema["choice_catalog"]["functions_by_stencil"][units[args[0]]["stencil"]]
                    if pred == "role":
                        assert args[1] in schema["choice_catalog"]["roles_by_stencil"][units[args[0]]["stencil"]]
                elif source.get("input") == "system.flows":
                    assert source["id"] in flows
                    producer = "DFD flow property"
                elif source.get("input") == "system.ground_roles":
                    producer = "ground station to satellite relation"
                elif source.get("input", "").startswith("settings.attacker"):
                    producer = "attacker assumptions"
                elif source.get("input", "").startswith("settings."):
                    producer = "scenario selection"
                elif source.get("calculation") == "directed_ground_route":
                    assert all(fid in flows for fid in source["flows"])
                    intermediate = source["nodes"][1:-1]
                    assert all("data_forward" in units[node].get("functions", []) for node in intermediate)
                    producer = "DFD directed route calculation"
                elif source.get("calculation") in {"satval_contact", "satval_attacker_contact"}:
                    assert source.get("engine") == "SatVAL" and source.get("orbit_scenario")
                    samples = source.get("contact_samples_utc") or source.get("frame_samples_utc") or source.get("signal_samples_utc")
                    assert samples, (goal, leaf["fact"])
                    producer = "SatVAL Orekit contact calculation"
                    if pred == "link" and args[3].startswith("rf_"):
                        rf_contacts.append({"fact": leaf["fact"], "kind": args[3], "samples": samples,
                                            "from": args[0], "to": args[1]})
                else:
                    raise AssertionError((goal, leaf["fact"], source))
                rows.append({"goal": goal, "fact": leaf["fact"], "predicate": pred,
                             "property": field, "producer": producer,
                             "stencil": units[args[0]]["stencil"] if args[0] in units else
                                        flows[args[0]]["stencil"] if args[0] in flows else "",
                             "source": source})
        if goal == "IMP-0007":
            uplink = next(row for row in rf_contacts if row["from"] == "rf_transmitter" and row["kind"] == "rf_frame")
            downlink = next(row for row in rf_contacts if row["to"] == "rf_receiver" and row["kind"] == "rf_frame")
            pair = next(((before, after) for before in uplink["samples"] for after in downlink["samples"]
                         if before < after), None)
            assert pair, "IMP-0007 has no replay-before-downlink RF contact ordering"
            temporal.append({"goal": goal, "uplink_utc": pair[0], "downlink_utc": pair[1],
                             "basis": "sampled SatVAL RF frame contacts; command processing delay not modeled"})
    assert len(graphs) == 8
    xsb_lines = (BASE / "xsb_summary.txt").read_text(encoding="utf-8-sig")
    passed = re.findall(r"PASS:(imp\d{4}):0", xsb_lines)
    failed = re.findall(r"FAIL:(imp\d{4}):0", xsb_lines)
    assert not failed and set(passed) == {f"imp{i:04d}" for i in range(7, 15)}, (passed, failed)
    report = {"goals": len(graphs), "proof_leaf_sources": len(rows),
              "producer_counts": dict(Counter(row["producer"] for row in rows)),
              "all_leaves_have_inputs": True, "all_rf_contacts_orekit": True,
              "xsb_passed_goals": len(passed),
              "ui_editor_connected": False,
              "temporal_checks": temporal, "rows": rows}
    (BASE / "leaf_input_audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Audited {len(rows)} leaf sources across {len(graphs)} IMP proofs; "
          f"all from DFD/scenario or SatVAL, replay contact order verified")


if __name__ == "__main__":
    main()
