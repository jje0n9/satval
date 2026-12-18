"""Rebuild eight IMP witnesses through the static.P producer, then run XSB.

RF contacts in these contract fixtures are explicit calculation witnesses from
the earlier rule suite.  They test the DFD/attacker/scenario -> static.P bridge,
not real orbit geometry or a live editor session.
"""
from __future__ import annotations

from collections import defaultdict
from copy import deepcopy
import argparse
import json
from pathlib import Path
import re

from satval_rules.verify import xsb_program
from sparta_rules.static_generator import generate_static
from sparta_rules.trace_graph_v2 import atom_parts
from sparta_rules.verify_v2 import CASES

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/01a230a3-292e-7120-9d10-c47b92441870/v2_generated_static"
RULE_TEXT = (ROOT / "satval_rules_v2.P").read_text(encoding="utf-8")
SELECTED = {
    "replay_export": ("IMP-0007",),
    "propulsion_safing_bridge": ("IMP-0008",),
    "configuration_impact": ("IMP-0009",),
    "payload_data_impact": ("IMP-0010",),
    "uplink_jam": ("IMP-0011", "IMP-0013"),
    "software_supply_chain_impact": ("IMP-0012",),
    "timing_impact": ("IMP-0014",),
    "pnt_spoof_impact": ("IMP-0014",),
}
GOAL_CASE = {
    "IMP-0007": "replay_export",
    "IMP-0008": "propulsion_safing_bridge",
    "IMP-0009": "configuration_impact",
    "IMP-0010": "payload_data_impact",
    "IMP-0011": "uplink_jam",
    "IMP-0012": "software_supply_chain_impact",
    "IMP-0013": "uplink_jam",
    "IMP-0014": "pnt_spoof_impact",
}


def _record(raw: str) -> tuple[str, list[str]]:
    name, args = atom_parts(raw)
    return name, list(args)


def model_from_case(case: dict) -> tuple[dict, dict, dict]:
    atoms = [_record(raw) for raw in case["facts"]]
    owners = {a[0]: a[1] for p, a in atoms if p == "componentOf"}
    kinds = {a[0]: a[1] for p, a in atoms if p == "asset"}
    flow_parts = {a[0]: a[1:] for p, a in atoms if p == "flow"}
    flow_kinds = {a[0]: a[1] for p, a in atoms if p == "flowKind"}
    carries = defaultdict(list)
    for pred, args in atoms:
        if pred == "carries":
            carries[args[0]].append(args[1])
    resources = {a[0]: a[1] for p, a in atoms if p == "initialControl"}
    ground_paths = [a for p, a in atoms if p == "groundPath"]
    for src, dst, fid in ground_paths:
        flow_parts[fid] = [src, dst]
        flow_kinds[fid] = "ground_to_ground"
        stored = [a[1] for p, a in atoms if p == "stores" and a[0] == dst]
        carries[fid].extend(stored or ["command"])

    # The original rule fixtures omit some benign DFD containment facts. Fill
    # those as editable objects; never add an attacker/compromise result.
    for _, ends in flow_parts.items():
        for node in ends:
            if node not in owners and node not in kinds:
                if node == "navsrc":
                    kinds[node] = "environment"
                else:
                    owners[node] = "gs1"
    for pred, args in atoms:
        if pred == "entryPoint" and args[0] not in owners and args[0] not in kinds:
            owners[args[0]] = "supplier1" if "supplier1" in owners.values() else "gs1"
        if pred in {"stores", "role", "func", "hasInterface", "safeCallable", "safeModeFeature", "records"}:
            node = args[0]
            if node not in owners and node not in kinds:
                owners[node] = "gs1"
    for owner in owners.values():
        kinds.setdefault(owner, "satellite" if owner.startswith("s") and owner != "supplier1" else
                         "supplier" if owner.startswith("supplier") else "ground_station")
    kinds.setdefault("s1", "satellite")
    if "gs1" in owners.values():
        kinds.setdefault("gs1", "ground_station")
    units = {node: {"id": node, "asset": owner, "roles": [], "functions": [],
                    "interfaces": [], "stores": [], "records": [], "safe_callable": [],
                    "safe_features": [], "auth_processor_for": []}
             for node, owner in owners.items()}
    system = {"assets": [{"id": aid, "kind": kind} for aid, kind in sorted(kinds.items())],
              "units": list(units.values()), "flows": [], "ground_roles": [], "public_material": []}
    settings = {"entry_points": [], "initial_modes": {},
                "attacker": {"initial_control": [], "credentials": [], "service_rights": [],
                             "procurement_options": [], "tool_target_roles": []},
                "events": []}
    calculations = {"links": {}, "attacker_links": [], "physical": []}
    for fid, (src, dst) in sorted(flow_parts.items()):
        kind = flow_kinds.get(fid)
        if kind is None:
            kind = "intra_segment" if owners.get(src) == owners.get(dst) else "generic"
        system["flows"].append({"id": fid, "from": src, "to": dst, "kind": kind,
                                "carries": sorted(set(carries[fid]))})
    for pred, args in atoms:
        if pred == "role":
            units[args[0]]["roles"].append(args[1])
        elif pred == "func":
            units[args[0]]["functions"].append(args[1])
        elif pred == "stores":
            units[args[0]]["stores"].append({"kind": args[1], "subject": args[2]})
        elif pred == "records":
            units[args[0]]["records"].append({"flow": args[1], "kind": args[2]})
        elif pred == "hasInterface":
            units[args[0]]["interfaces"].append(args[1])
        elif pred == "safeCallable":
            units[args[0]]["safe_callable"].append(args[1])
        elif pred == "safeModeFeature":
            units[args[0]]["safe_features"].append(args[1])
        elif pred == "authProcessorFor":
            units[args[0]]["auth_processor_for"].append(args[1])
        elif pred == "groundRole":
            system["ground_roles"].append({"station": args[0], "satellite": args[1], "role": args[2]})
        elif pred == "entryPoint":
            settings["entry_points"].append(args[0])
        elif pred == "initialMode":
            settings["initial_modes"][args[0]] = args[1]
        elif pred == "initialControl":
            settings["attacker"]["initial_control"].append({"id": args[0], "type": args[1]})
        elif pred == "credentialScope":
            settings["attacker"]["credentials"].append({"resource": args[0], "service": args[1], "use": args[2]})
        elif pred == "link":
            src, dst, fid, capability = args
            if src in resources or dst in resources:
                resource = src if src in resources else dst
                calculations["attacker_links"].append({"resource": resource, "flow": fid,
                    "capability": capability, "evidence": {"fixture": case["id"], "verified_geometry": False}})
            else:
                calculations["links"].setdefault(fid, {"capabilities": [],
                    "evidence": {"fixture": case["id"], "verified_geometry": False}})["capabilities"].append(capability)
    return system, settings, calculations


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    by_id = {case["id"]: case for case in CASES}
    report = []
    for name, goals in SELECTED.items():
        case = by_id[name]
        system, settings, calculations = model_from_case(case)
        settings["goal"] = {"target": "s1", "technique": goals[0]}
        facts = generate_static(system, settings, calculations)
        missing = sorted(set(case["facts"]) - {f"{pred}({','.join(args)})" for pred, args in facts.facts})
        if missing:
            raise AssertionError((name, missing))
        base = OUT / name
        base.mkdir(exist_ok=True)
        for filename, value in [("system.json", system), ("settings.json", settings),
                                ("calculation_fixture.json", calculations)]:
            (base / filename).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (base / "static.P").write_text(facts.prolog(settings["goal"]), encoding="utf-8")
        (base / "static.evidence.json").write_text(json.dumps(facts.evidence(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        checks = {"id": name, "facts": [f"{pred}({','.join(args)})" for pred, args in facts.facts],
                  "yes": [f"impact(s1,'{goal}')" for goal in goals], "no": []}
        (base / "check.P").write_text(xsb_program(RULE_TEXT, checks), encoding="utf-8")
        for goal in goals:
            if GOAL_CASE.get(goal) != name:
                continue
            goal_dir = OUT / "goals" / goal
            goal_dir.mkdir(parents=True, exist_ok=True)
            (goal_dir / "static.P").write_text(
                facts.prolog({"target": "s1", "technique": goal}), encoding="utf-8")
            (goal_dir / "static.evidence.json").write_text(
                json.dumps(facts.evidence(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            (goal_dir / "system.json").write_text(json.dumps(system, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            goal_settings = {**settings, "goal": {"target": "s1", "technique": goal}}
            (goal_dir / "settings.json").write_text(json.dumps(goal_settings, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            (goal_dir / "calculation_fixture.json").write_text(
                json.dumps(calculations, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        report.append({"case": name, "goals": goals, "generated_facts": len(facts.facts),
                       "case_facts_reproduced": True, "xsb": "pending"})
        # Remove one indispensable input and rebuild through the producer. This
        # tests the static bridge's negative behavior, not only the positive path.
        bad_system, bad_settings, bad_calculations = deepcopy((system, settings, calculations))
        if name == "replay_export":
            next(u for u in bad_system["units"] if u["id"] == "store1")["records"] = []
            removed = "command recording"
        elif name == "propulsion_safing_bridge":
            next(u for u in bad_system["units"] if u["id"] == "fdir1")["functions"] = []
            removed = "propulsion safing function"
        elif name in {"configuration_impact", "payload_data_impact", "timing_impact"}:
            next(u for u in bad_system["units"] if u["id"] == "unit1")["functions"] = []
            removed = "configuration write function"
        elif name == "uplink_jam":
            bad_calculations["attacker_links"] = []
            removed = "attacker RF contact"
        elif name == "software_supply_chain_impact":
            next(u for u in bad_system["units"] if u["id"] == "loader1")["functions"] = []
            removed = "software package load function"
        elif name == "pnt_spoof_impact":
            bad_calculations["attacker_links"] = []
            removed = "PNT spoofing contact"
        else:
            raise AssertionError(name)
        bad_facts = generate_static(bad_system, bad_settings, bad_calculations)
        bad_dir = OUT / (name + "_missing")
        bad_dir.mkdir(exist_ok=True)
        (bad_dir / "static.P").write_text(bad_facts.prolog(bad_settings["goal"]), encoding="utf-8")
        bad_checks = {"id": name + "_missing", "facts": [f"{pred}({','.join(args)})" for pred, args in bad_facts.facts],
                      "yes": [], "no": [f"impact(s1,'{goal}')" for goal in goals]}
        (bad_dir / "check.P").write_text(xsb_program(RULE_TEXT, bad_checks), encoding="utf-8")
        report[-1]["negative_removed"] = removed
        report[-1]["negative_generated_facts"] = len(bad_facts.facts)
    (OUT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    assert len(GOAL_CASE) == 8
    print(f"Generated {len(report)} DFD/scenario fixtures covering {len(set(g for r in report for g in r['goals']))} IMP goals")


def summarize() -> None:
    path = OUT / "xsb_summary.txt"
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    passes = re.findall(r"PASS:([a-z0-9_]+):(\d+)", "\n".join(lines))
    failures = re.findall(r"FAIL:([a-z0-9_]+):(\d+)", "\n".join(lines))
    expected = {(name + suffix, str(i)) for name, goals in SELECTED.items()
                for suffix in ("", "_missing") for i in range(len(goals))}
    assert not failures, failures
    assert set(passes) == expected, (sorted(expected - set(passes)), sorted(set(passes) - expected))
    report_path = OUT / "report.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    for row in report:
        row["xsb"] = "pass"
        row["negative_xsb"] = "pass"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"XSB passed {len(passes)} positive/negative assertions for {len(SELECTED)} DFD/scenario fixtures")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summarize", action="store_true")
    args = parser.parse_args()
    summarize() if args.summarize else main()
