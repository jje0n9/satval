"""Generate conservative SPARTA static.P facts from DFD and scenario inputs.

The optional orbit adapter reuses SatVAL's geometry/RF calculations, never its
attack rules.  Missing evidence produces no positive link/opportunity fact.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
from typing import Any


ATOM = re.compile(r"^[a-z][A-Za-z0-9_]*$")
PREDICATE_ARITY = {
    "asset": 2, "componentOf": 2, "role": 2, "func": 2,
    "flow": 3, "flowKind": 2, "carries": 2, "flowProtection": 3,
    "stores": 3, "publiclyAvailable": 2, "records": 3,
    "hasInterface": 2, "authProcessorFor": 2, "groundRole": 3,
    "operatedBy": 2, "toolTargetRole": 2, "credentialScope": 3,
    "groundSessionScope": 3, "vpnSessionScope": 3, "serviceRightScope": 3, "supplierAccess": 3, "distinctUnit": 2, "initialControl": 2,
    "procurementOption": 3, "entryPoint": 1, "initialMode": 2,
    "safeCallable": 2, "safeModeFeature": 2, "scenarioEvent": 2,
    "link": 4, "groundPath": 3, "physicalOpportunity": 3, "onboardCommandRoute": 4,
}
FLOW_KINDS = {
    "uplink", "downlink", "crosslink", "intra_segment",
    "ground_to_ground", "user_io", "environment_signal", "generic",
}
GROUND_KINDS = {"ground_to_ground", "user_io", "generic", "intra_segment"}
RF_KINDS = {"uplink", "downlink", "crosslink"}
PHYSICAL_KINDS = {
    "proximity", "docking", "laser_exposure", "hpm_exposure", "intercept",
    "em_observation", "thermal_observation", "power_observation", "test_access",
    "emp_exposure", "sensor_field_of_view",
}


def atom(value: Any, label: str) -> str:
    if not isinstance(value, str) or not ATOM.fullmatch(value):
        raise ValueError(f"{label} must be a lower-case-start Prolog atom: {value!r}")
    return value


def goal_term(goal: dict) -> str:
    """Map a selected objective to an existing rule conclusion."""
    target = atom(goal["target"], "goal.target")
    technique = goal["technique"]
    if re.fullmatch(r"IMP-\d{4}(?:\.\d{2})?", technique):
        return f"impact({target},'{technique}')"
    if technique == "EXF-0003.02":
        flow = atom(goal["flow"], "goal.flow")
        kind = atom(goal["data_kind"], "goal.data_kind")
        if kind not in {"telemetry", "status_event", "payload_science"}:
            raise ValueError(f"Unsupported downlink data kind: {kind!r}")
        return f"capturedTraffic({target},{flow},{kind})"
    raise ValueError(f"Unsupported goal: {technique!r}")


def _items(obj: dict, key: str) -> list:
    value = obj.get(key, [])
    if not isinstance(value, list):
        raise ValueError(f"{key} must be a list")
    return value


def _utc(value: str) -> datetime:
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, ValueError) as exc:
        raise ValueError(f"Invalid UTC date: {value!r}") from exc
    if dt.tzinfo is None:
        raise ValueError(f"Date requires UTC offset: {value!r}")
    return dt.astimezone(timezone.utc)


@dataclass
class Facts:
    facts: dict[tuple[str, tuple[str, ...]], list[dict]] = field(default_factory=dict)

    def add(self, predicate: str, *args: str, evidence: dict) -> None:
        if predicate not in PREDICATE_ARITY or len(args) != PREDICATE_ARITY[predicate]:
            raise ValueError(f"Undeclared predicate or wrong arity: {predicate}/{len(args)}")
        clean = tuple(atom(arg, predicate) for arg in args)
        self.facts.setdefault((predicate, clean), []).append(evidence)

    def has(self, predicate: str, *args: str) -> bool:
        return (predicate, tuple(args)) in self.facts

    def prolog(self, goal: dict | None = None) -> str:
        lines = ["% Generated SPARTA static.P. Facts are inputs, not attack results."]
        for predicate, args in sorted(self.facts):
            lines.append(f"{predicate}({','.join(args)}).")
        if goal:
            lines.append(f"attackGoal({goal_term(goal)}).")
        return "\n".join(lines) + "\n"

    def evidence(self) -> list[dict]:
        return [
            {"fact": f"{pred}({','.join(args)}).", "sources": self.facts[(pred, args)]}
            for pred, args in sorted(self.facts)
        ]


def _validate_model(system: dict, settings: dict) -> tuple[dict, dict, dict]:
    assets = {}
    units = {}
    flows = {}
    for item in _items(system, "assets"):
        ident = atom(item["id"], "asset.id")
        if ident in assets:
            raise ValueError(f"Duplicate asset: {ident}")
        assets[ident] = item
        atom(item["kind"], "asset.kind")
    for item in _items(system, "units"):
        ident = atom(item["id"], "unit.id")
        if ident in units or ident in assets:
            raise ValueError(f"Duplicate object: {ident}")
        owner = atom(item["asset"], "unit.asset")
        if owner not in assets:
            raise ValueError(f"Unit {ident} has unknown asset {owner}")
        units[ident] = item
    nodes = set(assets) | set(units)
    for item in _items(system, "flows"):
        ident = atom(item["id"], "flow.id")
        if ident in flows or ident in nodes:
            raise ValueError(f"Duplicate flow/object: {ident}")
        src, dst = item["from"], item["to"]
        if src not in nodes or dst not in nodes:
            raise ValueError(f"Flow {ident} has unknown endpoint")
        if item["kind"] not in FLOW_KINDS:
            raise ValueError(f"Flow {ident} has unsupported kind")
        flows[ident] = item
    for entry in _items(settings, "entry_points"):
        if entry not in nodes:
            raise ValueError(f"Entry {entry!r} is not a DFD element")
    goal = settings.get("goal")
    if goal is not None and goal.get("target") not in nodes:
        raise ValueError("Goal target must be a drawn DFD element")
    attacker = settings.get("attacker", {})
    controlled = _items(attacker, "initial_control")
    procurable = _items(attacker, "procurement_options")
    control_ids = [item["id"] for item in controlled]
    procurement_ids = [item["id"] for item in procurable]
    if len(control_ids) != len(set(control_ids)) or len(procurement_ids) != len(set(procurement_ids)):
        raise ValueError("Attacker resource IDs must be unique in each starting category")
    if set(control_ids) & set(procurement_ids):
        raise ValueError("One resource cannot be both initially controlled and awaiting procurement")
    return assets, units, flows


def _owner(node: str, units: dict) -> str:
    return units[node]["asset"] if node in units else node


def _base_facts(system: dict, settings: dict, facts: Facts, assets: dict, units: dict, flows: dict) -> None:
    for aid, a in assets.items():
        facts.add("asset", aid, a["kind"], evidence={"input": "system.assets", "id": aid})
    for uid, u in units.items():
        src = {"input": "system.units", "id": uid}
        facts.add("componentOf", uid, u["asset"], evidence=src)
        for value in u.get("roles", []):
            facts.add("role", uid, value, evidence=src)
        for value in u.get("functions", []):
            facts.add("func", uid, value, evidence=src)
        for value in u.get("interfaces", []):
            facts.add("hasInterface", uid, value, evidence=src)
        if u.get("operator"):
            if u["operator"] not in assets:
                raise ValueError(f"{uid}: operator must name a DFD asset")
            facts.add("operatedBy", uid, u["operator"], evidence=src)
        for value in u.get("safe_callable", []):
            facts.add("safeCallable", uid, value, evidence=src)
        for value in u.get("safe_features", []):
            if value == "authentication_relaxed":
                raise ValueError("authentication_relaxed belongs to a specific command flow")
            facts.add("safeModeFeature", uid, value, evidence=src)
        for record in u.get("stores", []):
            if record["subject"] not in assets:
                raise ValueError(f"{uid}: stored subject must name an asset")
            facts.add("stores", uid, record["kind"], record["subject"], evidence=src)
        for record in u.get("records", []):
            if record["flow"] not in flows:
                raise ValueError(f"{uid}: records unknown flow")
            if not any(item.get("kind") == record["kind"] for item in u.get("stores", [])):
                raise ValueError(f"{uid}: recorded data kind must also be stored there")
            facts.add("records", uid, record["flow"], record["kind"], evidence=src)
        for flowid in u.get("auth_processor_for", []):
            if flowid not in flows:
                raise ValueError(f"{uid}: unknown auth flow")
            if "command" not in flows[flowid].get("carries", []):
                raise ValueError(f"{uid}: auth flow must carry commands")
            facts.add("authProcessorFor", uid, flowid, evidence=src)
    for fid, f in flows.items():
        src = {"input": "system.flows", "id": fid}
        facts.add("flow", fid, f["from"], f["to"], evidence=src)
        facts.add("flowKind", fid, f["kind"], evidence=src)
        for kind in f.get("carries", []):
            facts.add("carries", fid, kind, evidence=src)
        for feature, state in f.get("protection", {}).items():
            if state not in ("used", "not_used", "unknown"):
                raise ValueError(f"Flow {fid}: invalid protection state")
            if state != "unknown":
                facts.add("flowProtection", fid, feature, state, evidence=src)
        for feature in f.get("safe_features", []):
            if feature == "authentication_relaxed" and "command" not in f.get("carries", []):
                raise ValueError(f"{fid}: authentication_relaxed needs a command flow")
            facts.add("safeModeFeature", fid, feature, evidence=src)
    for rec in _items(system, "ground_roles"):
        if rec["station"] not in assets or rec["satellite"] not in assets:
            raise ValueError("ground_roles must reference DFD assets")
        if assets[rec["station"]]["kind"] != "ground_station" or assets[rec["satellite"]]["kind"] != "satellite":
            raise ValueError("ground_roles must link ground_station to satellite")
        facts.add("groundRole", rec["station"], rec["satellite"], rec["role"],
                  evidence={"input": "system.ground_roles", "record": rec})
    for rec in _items(system, "public_material"):
        if rec["subject"] not in assets:
            raise ValueError("public_material subject must reference an asset")
        facts.add("publiclyAvailable", rec["subject"], rec["kind"],
                  evidence={"input": "system.public_material", "record": rec})
    for entry in _items(settings, "entry_points"):
        facts.add("entryPoint", entry, evidence={"input": "settings.entry_points"})
    for sat, mode in settings.get("initial_modes", {}).items():
        if sat not in assets or assets[sat]["kind"] != "satellite":
            raise ValueError(f"Initial mode target is not a satellite: {sat}")
        if mode not in ("pre_launch", "operational", "safe"):
            raise ValueError(f"Invalid initial mode: {mode}")
        facts.add("initialMode", sat, mode, evidence={"input": "settings.initial_modes"})
    attacker = settings.get("attacker", {})
    for rec in _items(attacker, "initial_control"):
        facts.add("initialControl", rec["id"], rec["type"],
                  evidence={"input": "settings.attacker.initial_control", "id": rec["id"]})
    for rec in _items(attacker, "procurement_options"):
        facts.add("procurementOption", rec["id"], rec["provider"], rec["type"],
                  evidence={"input": "settings.attacker.procurement_options", "id": rec["id"]})
    known_resources = {rec["id"] for rec in _items(attacker, "initial_control")} | {
        rec["id"] for rec in _items(attacker, "procurement_options")}
    for rec in _items(attacker, "mounted_equipment"):
        if rec["instrument"] not in known_resources or rec["platform"] not in known_resources:
            raise ValueError("Mounted equipment needs named instrument and platform resources")
        facts.add("componentOf", rec["instrument"], rec["platform"],
                  evidence={"input": "settings.attacker.mounted_equipment", "record": rec})
    for rec in _items(attacker, "tool_target_roles"):
        facts.add("toolTargetRole", rec["resource"], rec["role"],
                  evidence={"input": "settings.attacker.tool_target_roles", "record": rec})
    for rec in _items(attacker, "credentials"):
        facts.add("credentialScope", rec["resource"], rec["service"], rec["use"],
                  evidence={"input": "settings.attacker.credentials", "record": rec})
        if target := rec.get("session_target"):
            gateway = rec["service"]
            if rec["use"] != "login" or target == gateway or any(
                node not in units or assets[units[node]["asset"]]["kind"] != "ground_station"
                for node in (gateway, target)
            ):
                raise ValueError("Session scope requires a ground gateway login and a distinct ground management element")
            facts.add("groundSessionScope", rec["resource"], gateway, target,
                      evidence={"input": "settings.attacker.credentials.session_target", "record": rec})
    for rec in _items(attacker, "service_rights"):
        facts.add("serviceRightScope", rec["resource"], rec["provider"], rec["use"],
                  evidence={"input": "settings.attacker.service_rights", "record": rec})
    controls = {rec["id"]: rec["type"] for rec in _items(attacker, "initial_control")}
    for rec in _items(attacker, "supplier_accesses"):
        resource, supplier, module = rec["resource"], rec["supplier"], rec["module"]
        if controls.get(resource) != "supplier_insider":
            raise ValueError("Supplier access needs an initially controlled supplier insider")
        if supplier not in assets or assets[supplier]["kind"] != "supplier":
            raise ValueError("Supplier access must reference a supplier DFD asset")
        if module not in units or assets[units[module]["asset"]]["kind"] != "satellite" or \
                "software_module" not in units[module].get("roles", []):
            raise ValueError("Supplier access must reference an onboard software module")
        facts.add("supplierAccess", resource, supplier, module,
                  evidence={"input": "settings.attacker.supplier_accesses", "record": rec})
    for rec in _items(settings, "events"):
        if rec["target"] not in assets and rec["target"] not in units:
            raise ValueError("Event target must reference a DFD element")
        facts.add("scenarioEvent", rec["target"], rec["event"],
                  evidence={"input": "settings.events", "record": rec})


def _ground_routes(facts: Facts, assets: dict, units: dict, flows: dict, max_routes: int = 10000) -> None:
    """Enumerate simple, directional ground paths; retain each path's data kind."""
    adj = defaultdict(list)
    for fid, f in flows.items():
        if f["kind"] in GROUND_KINDS:
            src_owner, dst_owner = _owner(f["from"], units), _owner(f["to"], units)
            if assets[src_owner]["kind"] == "satellite" or assets[dst_owner]["kind"] == "satellite":
                continue
            if f["kind"] == "generic" and src_owner != dst_owner:
                # Cross-asset generic arrows are ambiguous; select a ground kind.
                continue
            adj[f["from"]].append((fid, f["to"], set(f.get("carries", []))))
    for src in adj:
        adj[src].sort()
    route_count = 0
    for start in sorted(adj):
        stack = [(start, (start,), (), None)]
        while stack:
            node, visited, path, kinds = stack.pop()
            for fid, dest, edge_kinds in adj.get(node, []):
                if dest in visited:
                    continue
                shared = edge_kinds if kinds is None else kinds & edge_kinds
                if not shared:
                    continue
                newpath = path + (fid,)
                payload = "|".join(newpath)
                rid = fid if len(newpath) == 1 else "route_" + sha256(payload.encode()).hexdigest()[:16]
                source = {"calculation": "directed_ground_route", "flows": list(newpath),
                          "nodes": list(visited + (dest,))}
                facts.add("groundPath", start, dest, rid, evidence=source)
                for kind in sorted(shared):
                    facts.add("carries", rid, kind, evidence=source)
                route_count += 1
                if route_count > max_routes:
                    raise ValueError("Ground routes exceed max_routes; refine DFD or raise explicit cap")
                if dest in adj and facts.has("func", dest, "data_forward"):
                    stack.append((dest, visited + (dest,), newpath, shared))


def _onboard_command_routes(facts: Facts, assets: dict, units: dict, flows: dict) -> None:
    """Validate designer-declared command continuations and transparent point-to-point relays."""
    internal = {}
    incoming = defaultdict(list)
    outgoing = defaultdict(list)
    for fid, f in flows.items():
        a, b = f["from"], f["to"]
        if "command" not in f.get("carries", []):
            continue
        incoming[b].append(fid)
        outgoing[a].append(fid)
        if a == b or a not in units or b not in units or units[a]["asset"] != units[b]["asset"]:
            continue
        sat = units[a]["asset"]
        if assets[sat]["kind"] != "satellite" or f["kind"] not in {"generic", "intra_segment"}:
            continue
        internal[fid] = sat

    def record(sat, legs, nodes):
        if len(legs) < 2:
            return
        ref = "cmdroute_" + sha256("|".join(legs).encode()).hexdigest()[:16]
        if not facts.has("onboardCommandRoute", sat, nodes[0], nodes[-1], ref):
            facts.add("onboardCommandRoute", sat, nodes[0], nodes[-1], ref,
                      evidence={"calculation": "onboard_command_route", "nodes": nodes, "flows": legs})

    # A declared route may span a C&DH boundary. Keep both sections inspectable.
    for fid, f in flows.items():
        for tail in _items(f, "command_routes"):
            if not isinstance(tail, list) or not tail or not all(isinstance(k, str) for k in tail):
                raise ValueError(f"{fid}: expected an ordered list of onward command flow IDs")
            legs = [fid, *tail]
            nodes = [f["from"]]
            sat = internal.get(fid)
            for leg in legs:
                if not sat or internal.get(leg) != sat or flows[leg]["from"] != nodes[-1]:
                    raise ValueError(f"{fid}: command route must follow connected command flows in one satellite")
                nodes.append(flows[leg]["to"])
            if len(set(nodes)) != len(nodes):
                raise ValueError(f"{fid}: command route revisits a component")
            record(sat, legs, nodes)
            for i, n in enumerate(nodes[1:-1], 1):
                if facts.has("role", n, "cdh"):
                    record(sat, legs[:i], nodes[:i + 1])
                    record(sat, legs[i:], nodes[i:])

    # With one command input and one command output, a declared data forwarder
    # has an unambiguous continuation. A fork or merge needs an explicit route.
    receivers = {f["to"] for f in flows.values() if f["kind"] == "uplink"}
    for first, sat in internal.items():
        source = flows[first]["from"]
        if (source not in receivers and not facts.has("role", source, "cdh") and
                facts.has("func", source, "data_forward") and len(incoming[source]) == 1 and
                incoming[source][0] in internal and len(outgoing[source]) == 1):
            continue  # This hop is included in the upstream chain.
        legs = [first]
        nodes = [source, flows[first]["to"]]
        seen = set(nodes)
        while facts.has("func", nodes[-1], "data_forward") and not facts.has("role", nodes[-1], "cdh"):
            relay = nodes[-1]
            if len(incoming[relay]) != 1 or len(outgoing[relay]) != 1:
                break
            leg = outgoing[relay][0]
            if internal.get(leg) != sat:
                break
            dest = flows[leg]["to"]
            if dest in seen:
                break
            legs.append(leg)
            nodes.append(dest)
            seen.add(dest)
            if facts.has("role", dest, "payload"):
                record(sat, legs.copy(), nodes.copy())
        record(sat, legs, nodes)


def _distinct_software_pairs(facts: Facts, assets: dict, units: dict, flows: dict) -> None:
    """Supply traceable inequality facts only for software pairs with a DFD coordination path."""
    def software(node: str) -> bool:
        return node in units and "software_module" in units[node].get("roles", []) and \
            assets[units[node]["asset"]]["kind"] == "satellite"

    def add_pair(first: str, second: str, route: list[str]) -> None:
        if first != second and software(first) and software(second) and \
                units[first]["asset"] == units[second]["asset"]:
            facts.add("distinctUnit", first, second,
                      evidence={"calculation": "dfd_distinct_software_modules",
                                "nodes": [first, second], "flows": route})

    for fid, flow in flows.items():
        if "bus_frame" in flow.get("carries", []):
            add_pair(flow["from"], flow["to"], [fid])
    for shared, unit in units.items():
        if "file_system" not in unit.get("roles", []):
            continue
        writes = [(fid, f["from"]) for fid, f in flows.items()
                  if f["to"] == shared and "command" in f.get("carries", [])]
        reads = [(fid, f["to"]) for fid, f in flows.items()
                 if f["from"] == shared and "command" in f.get("carries", [])]
        for write_id, first in writes:
            for read_id, second in reads:
                add_pair(first, second, [write_id, read_id])


def generate_static(system: dict, settings: dict, calculations: dict | None = None) -> Facts:
    """Build facts from validated DFD inputs and explicit link-mode results."""
    assets, units, flows = _validate_model(system, settings)
    facts = Facts()
    _base_facts(system, settings, facts, assets, units, flows)
    _distinct_software_pairs(facts, assets, units, flows)
    _ground_routes(facts, assets, units, flows)
    _onboard_command_routes(facts, assets, units, flows)
    calculations = calculations or {}
    for fid, result in calculations.get("links", {}).items():
        if fid not in flows or flows[fid]["kind"] not in RF_KINDS:
            raise ValueError(f"Calculated link lacks RF DFD flow: {fid}")
        for capability in result.get("capabilities", []):
            if capability not in ("rf_signal", "rf_frame", "optical_signal", "optical_frame"):
                raise ValueError(f"Bad link capability: {capability}")
            facts.add("link", flows[fid]["from"], flows[fid]["to"], fid, capability,
                      evidence={"calculation": "satval_contact", **result.get("evidence", {})})
    known_resources = {
        rec["id"] for rec in settings.get("attacker", {}).get("initial_control", [])
    } | {rec["id"] for rec in settings.get("attacker", {}).get("procurement_options", [])}
    resource_types = {
        rec["id"]: rec["type"] for key in ("initial_control", "procurement_options")
        for rec in settings.get("attacker", {}).get(key, [])
    }
    for item in calculations.get("attacker_links", []):
        fid = item["flow"]
        resource = item["resource"]
        if fid not in flows or resource not in known_resources:
            raise ValueError("Attacker link needs known resource and drawn target flow")
        f = flows[fid]
        allowed = ({"pnt_spoofer", "jammer"} if f["kind"] == "environment_signal" else
                   {"rf_transmitter", "transmitter", "rf_receiver", "receiver", "jammer", "control_spoofer", "rf_station"}
                   if f["kind"] == "uplink" else {"rf_receiver", "receiver", "jammer", "rf_station"})
        if f["kind"] == "environment_signal" and "pnt" not in f.get("carries", []):
            raise ValueError("Attacker environmental RF link must name a PNT flow")
        if resource_types[resource] not in allowed:
            raise ValueError(f"Attacker resource {resource} cannot use {f['kind']} flow")
        if resource_types[resource] == "jammer" and item["capability"] == "rf_frame":
            raise ValueError("Jammer cannot imply a valid RF frame")
        if resource_types[resource] in {"rf_receiver", "receiver"} and f["kind"] == "uplink":
            src, dst = f["from"], resource
        elif resource_types[resource] == "jammer" and f["kind"] == "downlink":
            src, dst = resource, f["to"]
        else:
            other = f["to"] if f["kind"] in {"uplink", "environment_signal"} else f["from"]
            src, dst = (resource, other) if f["kind"] in {"uplink", "environment_signal"} else (other, resource)
        facts.add("link", src, dst, fid, item["capability"],
                  evidence={"calculation": "satval_attacker_contact", **item["evidence"]})
    for item in calculations.get("physical", []):
        if item["resource"] not in known_resources:
            raise ValueError("Physical opportunity requires named attacker resource")
        if item["target"] not in assets and item["target"] not in units:
            raise ValueError("Physical opportunity target must be DFD element")
        if item["kind"] not in PHYSICAL_KINDS:
            raise ValueError("Unknown physical opportunity kind")
        facts.add("physicalOpportunity", item["resource"], item["target"], item["kind"],
                  evidence={"calculation": "satval_physical", **item["evidence"]})
    return facts


def _load_orbit_scenario(path: Path):
    # Lazy import keeps DFD-only generation usable without Orekit dependencies.
    import yaml
    from satval_input_generator.scenario import load_scenario, parse_gs

    sc = load_scenario(path)
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    stations = [sc.gs] if sc.gs else []
    for entry in raw.get("additional_ground_stations", []):
        if isinstance(entry, str):
            record = yaml.safe_load((path.parent / entry).read_text(encoding="utf-8"))
        else:
            record = entry
        stations.append(parse_gs(record))
    if len({s.id for s in stations}) != len(stations):
        raise ValueError("Duplicate orbit ground station")
    return sc, stations


def compute_orbit_calculations(system: dict, settings: dict, path: Path) -> dict:
    """Reuse SatVAL contact/geometry functions, retaining witness times internally."""
    from dataclasses import replace
    from satval_input_generator.antenna import RFPointing
    from satval_input_generator.contacts import eval_ground_flags
    from satval_input_generator.orbit import (eval_isl_link, sat_sat_dist_km,
                                               sat_sat_los_clear)
    from satval_input_generator.orbit_engine import OrbitEngine
    from satval_input_generator.utils import iter_times

    assets, units, flows = _validate_model(system, settings)
    sc, stations = _load_orbit_scenario(path)
    satcfg = {s.id: s for s in sc.sats}
    stationcfg = {s.id: s for s in stations}
    ts = OrbitEngine()
    ts.from_datetime(sc.time.start)
    ts.from_datetime(sc.time.end)
    sky = {sid: ts.satellite(s.tle_l1, s.tle_l2, s.tle_name) for sid, s in satcfg.items()}
    times = iter_times(sc.time.start, sc.time.end, sc.time.step_s)
    pointing = RFPointing(sc, ts, sky)
    operations = defaultdict(list)
    for rec in _items(settings, "station_operations"):
        key = (rec["station"], rec["satellite"])
        if key[0] not in stationcfg or key[1] not in satcfg:
            raise ValueError("station_operations names must exist in orbit scenario")
        start, end = _utc(rec["start_utc"]), _utc(rec["end_utc"])
        if start > end:
            raise ValueError("station operation start is after end")
        operations[key].append((start, end))
    output = {"links": {}, "attacker_links": [], "physical": [], "unresolved": []}

    def active(station: str, sat: str, dt: datetime) -> bool:
        return any(a <= dt <= b for a, b in operations[(station, sat)])

    for fid, f in flows.items():
        if f["kind"] not in RF_KINDS:
            continue
        if f.get("medium", "rf") == "optical":
            output["unresolved"].append({"flow": fid,
                                         "reason": "optical_pointing_model_not_available"})
            continue
        aid, bid = _owner(f["from"], units), _owner(f["to"], units)
        found_phys = found_frame = None
        signal_samples = []
        frame_samples = []
        if f["kind"] in {"uplink", "downlink"}:
            gs, sat = (aid, bid) if f["kind"] == "uplink" else (bid, aid)
            if gs not in stationcfg or sat not in satcfg:
                output["unresolved"].append({"flow": fid, "reason": "missing_station_or_satellite_orbit_profile"})
                continue
            if not any(rec.get("station") == gs and rec.get("satellite") == sat
                       for rec in system.get("ground_roles", [])):
                output["unresolved"].append({"flow": fid, "reason": "station_mission_role_missing"})
                continue
            if not operations[(gs, sat)]:
                output["unresolved"].append({"flow": fid, "reason": "no_station_operation_window"})
                continue
            variant = replace(sc, gs=stationcfg[gs])
            station_pointing = RFPointing(variant, ts, sky)
            for dt in times:
                if not active(gs, sat, dt):
                    continue
                flags = eval_ground_flags(variant, satcfg[sat], sky[sat], ts, dt, station_pointing)
                phys, frame = flags.gs_sat if f["kind"] == "uplink" else flags.sat_gs
                if phys and found_phys is None:
                    found_phys = dt
                if frame and found_frame is None:
                    found_frame = dt
                if phys:
                    signal_samples.append(dt.isoformat())
                if frame:
                    frame_samples.append(dt.isoformat())
        else:
            if aid not in satcfg or bid not in satcfg:
                output["unresolved"].append({"flow": fid, "reason": "missing_crosslink_orbit_profile"})
                continue
            for dt in times:
                t = ts.from_datetime(dt)
                distance = sat_sat_dist_km(sky[aid], sky[bid], t)
                if distance > sc.isl.max_km or (sc.isl.check_los and not sat_sat_los_clear(sky[aid], sky[bid], t)):
                    continue
                phys, frame = eval_isl_link(satcfg[aid], satcfg[bid], distance)
                if phys and found_phys is None:
                    found_phys = dt
                if frame and found_frame is None:
                    found_frame = dt
                if phys:
                    signal_samples.append(dt.isoformat())
                if frame:
                    frame_samples.append(dt.isoformat())
        caps = []
        medium = f.get("medium", "rf")
        if medium not in ("rf", "optical"):
            raise ValueError(f"Flow {fid}: invalid medium")
        if found_phys:
            caps.append(f"{medium}_signal")
        if found_frame:
            caps.append(f"{medium}_frame")
        if caps:
            output["links"][fid] = {
                "capabilities": caps,
                "evidence": {"flow": fid, "first_signal_utc": found_phys.isoformat(),
                             "first_frame_utc": found_frame.isoformat() if found_frame else None,
                             "signal_samples_utc": signal_samples,
                             "frame_samples_utc": frame_samples,
                             "orbit_scenario": str(path), "engine": "SatVAL"},
            }
    for req in _items(settings, "attacker_rf_targets"):
        fid, resource = req["flow"], req["resource"]
        if fid not in flows or flows[fid]["kind"] not in {"uplink", "downlink", "environment_signal"}:
            raise ValueError("attacker_rf_targets needs a drawn RF or PNT flow")
        resource_records = {r["id"]: r for k in ("initial_control", "procurement_options")
                            for r in settings.get("attacker", {}).get(k, [])}
        resource_types = {name: record["type"] for name, record in resource_records.items()}
        allowed = ({"pnt_spoofer", "jammer"} if flows[fid]["kind"] == "environment_signal" else
                   {"rf_transmitter", "transmitter", "jammer", "control_spoofer", "rf_station"}
                   if flows[fid]["kind"] == "uplink" else {"rf_receiver", "receiver", "jammer", "rf_station"})
        if resource_types.get(resource) not in allowed:
            raise ValueError(f"Resource {resource} lacks RF equipment for {fid}")
        f = flows[fid]
        if f["kind"] == "environment_signal":
            # The SatVAL spacecraft uplink receiver describes TT&C, not a PNT
            # sensor. Reusing att_ul here would silently certify the wrong RF
            # path even when a matching band label was entered.
            output["unresolved"].append({"flow": fid, "resource": resource,
                                         "reason": "pnt_receiver_signal_model_not_available"})
            continue
        sat = _owner(f["to"] if f["kind"] in {"uplink", "environment_signal"} else f["from"], units)
        if sat not in satcfg:
            output["unresolved"].append({"flow": fid, "resource": resource,
                                         "reason": "missing_target_satellite_orbit_profile"})
            continue
        jammer_on_downlink = resource_types[resource] == "jammer" and f["kind"] == "downlink"
        if jammer_on_downlink:
            station = _owner(f["to"], units)
            if station not in stationcfg or not operations[(station, sat)]:
                output["unresolved"].append({"flow": fid, "resource": resource,
                                             "reason": "jam_target_station_operation_missing"})
                continue
            if not any(rec.get("station") == station and rec.get("satellite") == sat
                       for rec in system.get("ground_roles", [])):
                output["unresolved"].append({"flow": fid, "resource": resource,
                                             "reason": "jam_target_station_mission_role_missing"})
                continue
            variant = replace(sc, gs=stationcfg[station])
            station_pointing = RFPointing(variant, ts, sky)
        first_phys = first_frame = None
        signal_samples = []
        frame_samples = []
        for dt in times:
            if jammer_on_downlink:
                if not active(station, sat, dt):
                    continue
                flags = eval_ground_flags(variant, satcfg[sat], sky[sat], ts, dt, station_pointing)
                # Same sample: intended downlink and jammer must reach the receiver.
                phys, frame = flags.att_gs[0] and flags.sat_gs[0], False
            else:
                flags = eval_ground_flags(sc, satcfg[sat], sky[sat], ts, dt, pointing)
                phys, frame = flags.att_ul if f["kind"] in {"uplink", "environment_signal"} else flags.sat_dl
            if phys and first_phys is None:
                first_phys = dt
            if frame and first_frame is None:
                first_frame = dt
            if phys:
                signal_samples.append(dt.isoformat())
            if frame:
                frame_samples.append(dt.isoformat())
        capabilities = (("rf_signal", first_phys), ("rf_frame", first_frame))
        if resource_types[resource] in {"jammer", "pnt_spoofer"}:
            capabilities = (("rf_signal", first_phys),)
        for capability, witness in capabilities:
            if witness:
                output["attacker_links"].append({"flow": fid, "resource": resource,
                    "capability": capability, "evidence": {"flow": fid, "resource": resource,
                    "first_contact_utc": witness.isoformat(), "orbit_scenario": str(path),
                    "contact_samples_utc": frame_samples if capability == "rf_frame" else signal_samples,
                    "engine": "SatVAL",
                    "contact_mode": "downlink_jammer_to_ground_receiver" if jammer_on_downlink else "attacker_rf"}})
    for req in _items(settings, "physical_requests"):
        resource, target, kind = req["resource"], req["target"], req["kind"]
        if kind not in PHYSICAL_KINDS:
            raise ValueError(f"Unknown physical kind: {kind}")
        if target not in assets and target not in units:
            raise ValueError(f"Unknown physical target: {target}")
        resource_types = {r["id"]: r["type"] for k in ("initial_control", "procurement_options")
                          for r in settings.get("attacker", {}).get(k, [])}
        if resource not in resource_types:
            raise ValueError(f"Unknown physical resource: {resource}")
        mounted_types = {resource_types[r["instrument"]]
                         for r in settings.get("attacker", {}).get("mounted_equipment", [])
                         if r["platform"] == resource and r["instrument"] in resource_types}
        available_types = {resource_types[resource]} | mounted_types
        required_types = {
            "proximity": {"satellite", "coorbital_satellite", "vehicle"},
            "docking": {"satellite", "coorbital_satellite", "vehicle"},
            "intercept": {"satellite", "coorbital_satellite", "kinetic_asset"},
            "laser_exposure": {"laser", "laser_emitter", "laser_hpm"},
            "hpm_exposure": {"hpm", "hpm_emitter", "laser_hpm"},
            "emp_exposure": {"emp_asset"},
            "sensor_field_of_view": {"decoy"},
            "em_observation": {"em_receiver"},
            "thermal_observation": {"thermal_sensor"},
            "power_observation": {"power_probe"},
            "test_access": {"test_instrument", "physical_access", "maintenance_tool"},
        }
        if not available_types & required_types[kind]:
            output["unresolved"].append({"resource": resource, "target": target,
                                         "reason": "required_attacker_equipment_missing"})
            continue
        if kind == "sensor_field_of_view":
            # Range and line of sight alone do not show that the decoy falls
            # inside the modeled sensor boresight and angular field of view.
            output["unresolved"].append({"resource": resource, "target": target,
                                         "reason": "sensor_pointing_fov_model_not_available"})
            continue
        target_asset = _owner(target, units)
        if kind == "test_access":
            interface = req.get("required_interface", "test_debug")
            if (target in units
                and target in settings.get("entry_points", [])
                and interface in units[target].get("interfaces", [])
                and any(e.get("target") == target and e.get("event") == "test_access"
                        for e in settings.get("events", []))):
                output["physical"].append({"resource": resource, "target": target,
                                           "kind": kind, "evidence": {"event": "test_access",
                                           "interface": interface}})
            else:
                output["unresolved"].append({"resource": resource, "target": target,
                                             "reason": "test_event_or_interface_missing"})
            continue
        max_range = req.get("max_range_km")
        if max_range is None or float(max_range) <= 0:
            output["unresolved"].append({"resource": resource, "target": target,
                                         "reason": "physical_range_missing"})
            continue
        if target_asset not in satcfg:
            output["unresolved"].append({"resource": resource, "target": target,
                                         "reason": "target_orbit_missing"})
            continue
        site = req.get("location")
        if kind in {"em_observation", "thermal_observation", "power_observation"} and (
            site in sky and site != resource
        ):
            output["unresolved"].append({"resource": resource, "target": target,
                                         "reason": "orbital_observation_must_use_platform_resource"})
            continue
        if site in sky and site != resource and not any(
            r["platform"] == site and r["instrument"] == resource
            for r in settings.get("attacker", {}).get("mounted_equipment", [])
        ):
            output["unresolved"].append({"resource": resource, "target": target,
                                         "reason": "instrument_platform_relation_missing"})
            continue
        if site == "attacker_site" and sc.att.lat is not None and sc.att.lon is not None:
            observer = ts.ground_site(sc.att.lat, sc.att.lon, elevation_m=sc.att.alt_m or 0)
            geometry = "ground_to_satellite"
        elif site in sky:
            observer = sky[site]
            geometry = "satellite_to_satellite"
        else:
            output["unresolved"].append({"resource": resource, "target": target,
                                         "reason": "resource_location_missing"})
            continue
        required = req.get("required_interface")
        exposure_interfaces = {"em_observation": "em_exposure",
                               "thermal_observation": "thermal_exposure",
                               "power_observation": "power_exposure"}
        if kind in exposure_interfaces and required != exposure_interfaces[kind]:
            output["unresolved"].append({"resource": resource, "target": target,
                                         "reason": "specific_exposure_interface_missing"})
            continue
        if kind in {"laser_exposure", "hpm_exposure"} and req.get("pointing_target") != target:
            output["unresolved"].append({"resource": resource, "target": target,
                                         "reason": "target_tracking_not_modeled"})
            continue
        if kind in {"docking", "em_observation", "thermal_observation", "power_observation"} and not required:
            output["unresolved"].append({"resource": resource, "target": target,
                                         "reason": "required_target_exposure_or_interface_missing"})
            continue
        if required and (target not in units or required not in units[target].get("interfaces", [])):
            output["unresolved"].append({"resource": resource, "target": target,
                                         "reason": "target_interface_not_modeled"})
            continue
        if kind == "docking" and not any(e.get("target") == target and
                                          e.get("event") == "docking_approach"
                                          for e in settings.get("events", [])):
            output["unresolved"].append({"resource": resource, "target": target,
                                         "reason": "docking_approach_not_modeled"})
            continue
        if kind in {"docking", "intercept"} and (
            geometry != "satellite_to_satellite" or req.get("max_relative_speed_km_s") is None
        ):
            output["unresolved"].append({"resource": resource, "target": target,
                                         "reason": "relative_motion_limit_missing"})
            continue
        for dt in times:
            t = ts.from_datetime(dt)
            if geometry == "ground_to_satellite":
                look = sky[target_asset].look_angles(observer, t)
                clear = look.elevation_deg >= float(req.get("min_elevation_deg", 0))
                distance = look.range_km
            else:
                distance = sat_sat_dist_km(observer, sky[target_asset], t)
                clear = sat_sat_los_clear(observer, sky[target_asset], t)
            motion_ok = True
            if kind in {"docking", "intercept"}:
                from math import dist
                speed = dist(observer.velocity_km_s(t), sky[target_asset].velocity_km_s(t))
                motion_ok = speed <= float(req["max_relative_speed_km_s"])
            if clear and motion_ok and distance <= float(max_range):
                output["physical"].append({"resource": resource, "target": target,
                                           "kind": kind, "evidence": {
                                               "first_opportunity_utc": dt.isoformat(),
                                               "distance_km": round(distance, 3),
                                               "max_range_km": float(max_range),
                                               "location": site, "required_interface": required,
                                               "pointing_target": req.get("pointing_target"),
                                               "orbit_scenario": str(path), "engine": "SatVAL"}})
                break
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate SPARTA static.P from DFD and scenario")
    parser.add_argument("--system", type=Path, required=True, help="DFD/system JSON")
    parser.add_argument("--settings", type=Path, required=True, help="Scenario and attacker JSON")
    parser.add_argument("--orbit-scenario", type=Path, help="Existing SatVAL YAML for geometry/RF")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    system = json.loads(args.system.read_text(encoding="utf-8"))
    settings = json.loads(args.settings.read_text(encoding="utf-8"))
    calculated = compute_orbit_calculations(system, settings, args.orbit_scenario) if args.orbit_scenario else {}
    facts = generate_static(system, settings, calculated)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(facts.prolog(settings.get("goal")), encoding="utf-8")
    evidence_path = args.out.with_suffix(".evidence.json")
    evidence_path.write_text(json.dumps({"facts": facts.evidence(),
                                         "unresolved": calculated.get("unresolved", [])},
                                        ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(facts.facts)} facts to {args.out}")
    print(f"Wrote evidence and unresolved conditions to {evidence_path}")


if __name__ == "__main__":
    main()
