"""Transactional editor commands applied to the canonical project model."""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timedelta, timezone
import math
import re
from uuid import uuid4

from satval_project import Project
from satval_project.prolog import ATOM, Fact, parse_term
from satval_project.scenario import entity_configs
from . import dfd, onboard
from .public_sources import set_public_source
from .storage import edit_inventory, move_store
from satval_project.inventory import atom, store_key


CAPABILITIES = {
    "hasJammer": "Jammer", "remoteUpdateCapable": "Remote update", "writableCodeStore": "Writable code store",
    "hasRFTransmitter": "RF transmission", "hasRFReceiver": "RF reception",
    "islEndpoint": "ISL interface", "providesTelemetry": "Telemetry",
    "modifiableOnBoardValues": "Command-value modification", "hasValidCredential": "Valid credential",
    "hasBootMemory": "Boot memory", "hasOperatingSystem": "Operating system",
    "hasAuditLog": "Audit log", "hasCryptoFunction": "Cryptographic function",
}
FACT_FORMS = {
    "networkServiceInfo": ("Network service", ["Asset", "Service", "Protocol", "Port", "Execution permission"]),
    "vulExists": ("Vulnerability", ["Asset", "Vulnerability ID", "Service", "Attack scope", "Outcome"]),
    "spaceProtocolInfo": ("Space communications protocol", ["Asset", "Direction", "Service", "Protocol", "Mode"]),
    "protocolAuthService": ("Protocol authentication", ["Asset", "Direction", "Protocol", "Status"]),
    "protocolConfService": ("Protocol encryption", ["Asset", "Direction", "Protocol", "Status"]),
    "protocolAntiReplay": ("Anti-replay protection", ["Asset", "Direction", "Protocol", "Status"]),
    "rfEndpoint": ("RF interface", ["Asset", "Direction"]),
    "localFileProtection": ("Storage access permission", ["Asset", "User", "Permission", "File path"]),
    "hasValidCredential": ("Held credential", ["Attacker", "Target asset"]),
    "reconSourceAvailable": ("Reconnaissance information", ["Satellite", "Information source", "Information type"]),
    "osintAvailable": ("Public information", ["Satellite"]),
    "hasPhysicalAccess": ("Physical access", ["Attacker", "Target asset"]),
}


def new_project(name: str = "New system model") -> Project:
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    return Project(name=name, scenario={
        "time": {"start_utc": now.isoformat().replace("+00:00", "Z"),
                 "end_utc": (now + timedelta(hours=12)).isoformat().replace("+00:00", "Z"), "step_seconds": 300},
        "frequency_map": {}, "entities": {"satellite": []},
    })


def finite(value, default=0):
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("Coordinates and dimensions must be finite numbers.")
    return value


def descendants(project: Project, root: str) -> set[str]:
    selected = {root}
    while True:
        expanded = selected | {node["id"] for node in project.graph()["nodes"] if node.get("parent_id") in selected
                               or node.get("storage", {}).get("host") in selected}
        if expanded == selected:
            return selected
        selected = expanded


def references(term: str, ids: set[str]) -> bool:
    if term.strip() in ids:
        return True
    inner = parse_term(term)
    return bool(inner and inner.arguments and any(references(arg, ids) for arg in inner.arguments))


def edit(project: Project, operation: dict) -> Project:
    # Clone before edits: failed commands never leave a half-modified document.
    p = Project.from_dict(project.to_dict())
    dfd.prepare(p)
    kind = operation["type"]
    if kind == "static_source":
        from satval_project.exchange import replace_static
        return replace_static(p, str(operation["text"]))
    nodes = {node["id"]: node for node in p.graph()["nodes"]}

    def node_id():
        value = operation["id"]
        if value not in nodes:
            raise ValueError("No element is selected.")
        return value

    if kind == "storage_host":
        node = nodes[node_id()]
        if "storage" in node and node.get("parent_id") and operation["host"] != node["parent_id"]:
            if "host_accounts" not in nodes.get(operation["host"], {}):
                raise ValueError("Select a host for the stored data.")
            kind = "update_node"
            operation = {"id": node["id"], "parent_id": operation["host"], "spatial": True}

    if kind == "rename_project":
        p.name = str(operation["name"]).strip() or "New system model"
    elif kind == "add_node":
        asset = operation["id"]
        if not isinstance(asset, str) or not ATOM.fullmatch(asset) or asset in nodes:
            raise ValueError("The ID must be unique, start with a lowercase letter, and contain letters, digits, or underscores.")
        template = operation["kind"]
        parent = operation.get("parent_id") or None
        label = operation.get("label") or asset
        if template in {"process", "data_store", "external_entity"}:
            if parent and parent not in nodes:
                raise ValueError("Parent asset not found.")
            p.diagram["nodes"][asset] = {"model_node": True, "kind": template, "dfd_type": template, "label": label}
            if parent:
                p.add_fact(Fact("componentOf", [asset, parent]).render() + ".")
        elif template in dfd.COMPONENTS:
            if parent and parent not in nodes:
                raise ValueError("Asset area for the new element not found.")
            dfd.add_component(p, asset, template, label, parent)
        else:
            physical = {"id": asset}
            if template == "satellite":
                physical["orbit"] = {"tle": {"name": label, "line1": "", "line2": ""}}
            p.add_node(asset, template, physical=physical, label=label)
        p.diagram["nodes"][asset].update(x=finite(operation.get("x")), y=finite(operation.get("y")))
        if template in {"satellite", "ground_station"}:
            p.diagram["nodes"][asset].update(container=True, width=600, height=440, trust_boundary=True)
        if operation.get("spatial"):
            if parent:
                dfd.place_in(p, asset, parent)
            dfd.synchronize(p)
    elif kind == "onboard_function":
        asset = node_id()
        owner = onboard.spacecraft_owners(nodes.values()).get(asset)
        onboard.set_function(p, owner, asset, operation.get("function"), operation.get("enabled"))
    elif kind == "operating_mode":
        asset = node_id()
        mode = operation.get("mode")
        if "operating_mode" not in nodes[asset] or mode not in ("", "nominal", "safe", "test"):
            raise ValueError("Select an operating mode for the satellite or component.")
        existing = [s for s in p.facts if s.fact.signature == "operatingMode/2"
                    and atom(s.fact.arguments[0]) == asset]
        if mode:
            text = Fact("operatingMode", [asset, mode]).render() + "."
            if existing:
                first = existing.pop(0)
                if atom(first.fact.arguments[1]) != mode:
                    p.replace_fact(first.id, text)
            else:
                p.add_fact(text)
        for statement in existing:
            p.remove_fact(statement.id)
    elif kind == "update_node":
        asset = node_id()
        meta = p.diagram["nodes"].setdefault(asset, {})
        if "label" in operation:
            meta["label"] = str(operation["label"]) or asset
        if "dfd_type" in operation:
            if operation["dfd_type"] not in {"process", "data_store", "external_entity"}:
                raise ValueError("Unsupported DFD element.")
            if operation["dfd_type"] != "data_store" and nodes[asset].get("storage", {}).get("fact_ids"):
                raise ValueError("An element with stored data and permissions must be a data store.")
            meta["dfd_type"] = operation["dfd_type"]
        if "trust_boundary" in operation:
            if type(operation["trust_boundary"]) is not bool:
                raise ValueError("Trust-boundary setting must be true or false.")
            meta["trust_boundary"] = operation["trust_boundary"]
        if "parent_id" in operation and (operation["parent_id"] or None) != nodes[asset].get("parent_id"):
            parent = operation["parent_id"] or None
            if parent and (parent not in nodes or parent in descendants(p, asset)):
                raise ValueError("The parent relationship is cyclic or the asset does not exist.")
            if nodes[asset]["kind"] in {"satellite", "attacker", "ground_station"} and parent:
                raise ValueError("Satellites, ground stations, and attackers are top-level assets.")
            move_store(p, nodes[asset], parent, nodes)
            for statement in list(p.facts):
                if statement.fact.signature == "componentOf/2" and statement.fact.arguments[0] == asset:
                    p.remove_fact(statement.id)
            if parent and nodes[asset].get("storage", {}).get("path", asset) != asset:
                meta["storage_parent"] = parent
            elif parent:
                p.add_fact(Fact("componentOf", [asset, parent]).render() + ".")
            elif nodes[asset]["kind"] == "component":
                meta.update(model_node=True, kind="process")
            onboard.move_functions(p, onboard.spacecraft_owners(nodes.values()),
                                   onboard.spacecraft_owners(p.graph()["nodes"]))
            if parent and operation.get("spatial"):
                dfd.place_in(p, asset, parent)
        if operation.get("spatial"):
            dfd.synchronize(p)
    elif kind in {"storage_material", "storage_reader", "storage_host", "host_account"}:
        edit_inventory(p, nodes[node_id()], nodes, operation)
    elif kind == "public_source":
        asset = node_id()
        if nodes[asset]["kind"] != "satellite":
            raise ValueError("Set public sources in the satellite security properties.")
        set_public_source(p, asset, operation.get("kind"), operation.get("enabled"))
    elif kind == "mission_links":
        asset = node_id()
        role = nodes[asset]["kind"]
        if role not in {"ground_station", "satellite"}:
            raise ValueError("Operational relationships belong to ground-station and satellite assets.")
        selected = operation.get("related_ids")
        if not isinstance(selected, list) or any(not isinstance(value, str) for value in selected):
            raise ValueError("Operational targets must be a list of asset IDs.")
        own_index = 0 if role == "ground_station" else 1
        other_index = 1 - own_index
        opposite = "satellite" if role == "ground_station" else "ground_station"
        matches = [s for s in p.facts if s.fact.signature == "compLink/2" and s.fact.arguments[own_index] == asset]
        existing = {s.fact.arguments[other_index] for s in matches}
        selected = list(dict.fromkeys(selected))
        # Preserve imported relationships of unknown type unless explicitly removed.
        if any(value not in existing and nodes.get(value, {}).get("kind") != opposite for value in selected):
            raise ValueError("Only ground-station to satellite operational relationships can be added.")
        for statement in matches:
            if statement.fact.arguments[other_index] not in selected:
                p.remove_fact(statement.id)
                p.diagram.setdefault("flow_metadata", {}).pop(statement.id, None)
        for value in selected:
            if value not in existing:
                args = [asset, value] if own_index == 0 else [value, asset]
                p.add_fact(Fact("compLink", args).render() + ".")
    elif kind == "container_resize":
        values = {key: finite(operation[key]) for key in ("x", "y", "width", "height") if key in operation}
        dfd.resize(p, operation["id"], values)
        if "label" in operation:
            boundary = next((b for b in p.diagram.get("boundaries", []) if b["id"] == operation["id"]), None)
            if boundary is not None:
                boundary["label"] = str(operation["label"])
    elif kind == "layout":
        if operation.get("spatial"):
            positions = {asset: {"x": finite(pos["x"]), "y": finite(pos["y"])} for asset, pos in operation.get("positions", {}).items()}
            dfd.spatial_move(p, positions)
        boundaries = {b["id"]: b for b in p.diagram.get("boundaries", [])}
        for asset, position in operation.get("positions", {}).items():
            if asset in nodes:
                p.diagram["nodes"].setdefault(asset, {}).update(x=finite(position["x"]), y=finite(position["y"]))
            elif asset in boundaries:
                boundaries[asset].update(x=finite(position["x"]), y=finite(position["y"]))
        if "viewport" in operation:
            viewport = operation["viewport"]
            zoom = finite(viewport.get("zoom"), 1)
            if not 0.05 <= zoom <= 4:
                raise ValueError("Zoom ratio is out of range.")
            p.diagram["viewport"] = {"x": finite(viewport.get("x")), "y": finite(viewport.get("y")), "zoom": zoom}
    elif kind == "delete_node":
        asset = node_id()
        removed = descendants(p, asset)
        opaque = [s for s in p.statements if s.opaque and any(re.search(rf"\b{re.escape(a)}\b", s.source) for a in removed)]
        if opaque:
            raise ValueError("A preserved advanced statement references this element. Review it before deleting the element.")
        removed_scopes = {(nodes[n]["storage"]["host"], nodes[n]["storage"]["path"])
                          for n in removed if "storage" in nodes[n]}
        for statement in list(p.statements):
            fact = statement.fact
            if not fact:
                continue
            key = store_key(fact)
            if key:
                remove = key in removed_scopes or key[0] in removed or (
                    fact.predicate == "dataArtifact" and atom(fact.arguments[2]) in removed)
            elif fact.signature == "onboardFunction/3":
                remove = any(atom(arg) in removed for arg in fact.arguments[:2])
            elif fact.signature == "hostAccount/2":
                remove = atom(fact.arguments[0]) in removed
            else:
                remove = any(references(arg, removed) for arg in fact.arguments)
            if remove:
                p.remove_fact(statement.id)
        entities = p.scenario.setdefault("entities", {})
        for key in ("attacker", "ground_station"):
            if entities.get(key, {}).get("id") in removed:
                entities.pop(key)
        entities["satellite"] = [config for k, config in entity_configs(p.scenario) if k == "satellite" and config["id"] not in removed]
        for asset in removed:
            p.diagram["nodes"].pop(asset, None)
        p.diagram["flows"] = [flow for flow in p.diagram.get("flows", []) if flow["source"] not in removed and flow["target"] not in removed]
        for boundary in p.diagram.get("boundaries", []):
            boundary["members"] = [member for member in boundary.get("members", []) if member not in removed]
        p.analysis["target_ids"] = [target for target in p.analysis.get("target_ids", []) if target not in removed]
    elif kind in {"flow_route", "reconnect_flow"}:
        flow_id = operation["id"]
        if flow_id not in {flow["id"] for flow in p.graph()["flows"]}:
            # Computed links have stable identities, but only their presentation
            # is editable. Never turn a drag into a declared connectivity fact.
            if kind != "flow_route" or not isinstance(flow_id, str) or not flow_id.startswith("physical_"):
                raise ValueError("Flow not found.")
            from .physical import calculate
            if flow_id not in {flow["id"] for flow in calculate(p)["flows"]}:
                raise ValueError("The calculated flow changed. Select the currently displayed line again.")
        meta = p.diagram.setdefault("flow_metadata", {}).setdefault(flow_id, {})
        if kind == "flow_route":
            offset = operation.get("offset")
            if offset is None:
                meta.pop("route_offset", None)
            else:
                if not isinstance(offset, dict) or any(offset.get(key) is None for key in ("x", "y")):
                    raise ValueError("A flow path needs x and y coordinates.")
                meta["route_offset"] = {key: finite(offset[key]) for key in ("x", "y")}
        else:
            source, target = operation["source"], operation["target"]
            if source not in nodes or target not in nodes:
                raise ValueError("Both endpoints of a flow must exist.")
            design = next((f for f in p.diagram.get("flows", []) if f["id"] == flow_id), None)
            if design is not None:
                design.update(source=source, target=target)
            else:
                statement = next(s for s in p.facts if s.id == flow_id)
                fact = Fact(statement.fact.predicate, [source, target, *statement.fact.arguments[2:]])
                p.replace_fact(flow_id, fact.render() + ".")
            for key in ("source_handle", "target_handle"):
                if operation.get(key):
                    if operation[key] not in {"left", "right", "top", "bottom"}:
                        raise ValueError("Unsupported connection handle.")
                    meta[key] = operation[key]
                else:
                    meta.pop(key, None)
    elif kind in {"add_flow", "update_flow"}:
        source, target = operation["source"], operation["target"]
        if source not in nodes or target not in nodes:
            raise ValueError("Both endpoints of a flow must exist.")
        flow_kind = operation["kind"]
        old_id = operation.get("id") if kind == "update_flow" else None
        old_meta = deepcopy(p.diagram.get("flow_metadata", {}).get(old_id, {}))
        keep_id = old_id and flow_kind in {"internal_bus", "network_access"} and any(s.id == old_id for s in p.facts)
        if old_id:
            if old_id not in {flow["id"] for flow in p.graph()["flows"]}:
                raise ValueError("Flow not found.")
            if not keep_id and any(s.id == old_id for s in p.facts):
                p.remove_fact(old_id)
            p.diagram["flows"] = [flow for flow in p.diagram.get("flows", []) if flow["id"] != old_id]
            p.diagram.setdefault("flow_metadata", {}).pop(old_id, None)
        if flow_kind in {"data_flow", "rf", "isl"}:
            flow = {"id": old_id or "f_" + uuid4().hex, "source": source, "target": target, "kind": flow_kind,
                    "label": str(operation.get("label", "")), "arguments": [], "origin": "design",
                    "analysis_excluded": operation.get("analysis_excluded") is True}
            p.diagram.setdefault("flows", []).append(flow)
            sid = flow["id"]
        else:
            sid = p.add_flow(source, target, flow_kind, protocol=operation.get("protocol", ""), port=operation.get("port", 0))
            if keep_id:
                added = next(s for s in p.statements if s.id == sid)
                p.replace_fact(old_id, added.fact.render() + ".")
                p.statements = [s for s in p.statements if s.id != sid]
                sid = old_id
        p.diagram.setdefault("flow_metadata", {})[sid] = {
            **{key: value for key, value in old_meta.items() if key == "route_offset"},
            **{key: str(operation[key]) for key in ("label", "source_handle", "target_handle") if operation.get(key)}}
    elif kind == "delete_flow":
        flow_id = operation["id"]
        if flow_id not in {flow["id"] for flow in p.graph()["flows"]}:
            raise ValueError("Flow not found.")
        if any(s.id == flow_id for s in p.facts):
            p.remove_fact(flow_id)
        p.diagram["flows"] = [flow for flow in p.diagram.get("flows", []) if flow["id"] != flow_id]
        p.diagram.setdefault("flow_metadata", {}).pop(flow_id, None)
    elif kind == "entry":
        p.set_entry(node_id())
    elif kind == "target":
        asset = node_id()
        if operation.get("goal_kind"):
            from satval_project.goals import selected_goal
            p.set_target(asset, goals=[selected_goal(p, asset, operation['goal_kind'], operation.get('attacker'))])
        elif operation.get("goal"):
            p.set_target(asset, goals=[operation["goal"]])
        else:
            if p.analysis.get("target_ids") != [asset]:
                for statement in list(p.statements):
                    if statement.fact and statement.fact.predicate == "attackGoal":
                        p.remove_fact(statement.id)
            p.analysis["target_ids"] = [asset]
    elif kind == "capability":
        asset = node_id()
        predicate = operation["predicate"]
        if predicate not in CAPABILITIES or predicate == "hasValidCredential":
            raise ValueError("Unsupported single-asset property.")
        matches = [s for s in p.facts if s.fact.predicate == predicate and s.fact.arguments == [asset]]
        if operation["enabled"] and not matches:
            p.add_fact(Fact(predicate, [asset]).render() + ".")
        elif not operation["enabled"]:
            for statement in matches:
                p.remove_fact(statement.id)
    elif kind == "fact":
        fact = Fact(operation["predicate"], operation["arguments"])
        protected = {"attacker", "satellite", "groundStation", "componentOf", "attackerLocated", "attackGoal", "linkCapable", "linkPrecedes", "temporalCrosslinkStep", "gsUplinkOverlapOpportunity"}
        old = next((s for s in p.facts if s.id == operation.get("statement_id")), None)
        if fact.predicate in protected or (old and old.fact.predicate in protected):
            raise ValueError("Edit this property through element, parent, Entry, or Target settings.")
        if operation.get("statement_id"):
            p.replace_fact(operation["statement_id"], fact.render() + ".")
        else:
            p.add_fact(fact.render() + ".")
    elif kind == "delete_fact":
        old = next((s for s in p.statements if s.id == operation["id"]), None)
        if old and old.fact and old.fact.predicate in {"attacker", "satellite", "groundStation", "componentOf", "attackerLocated", "attackGoal"}:
            raise ValueError("Edit this through element, parent, Entry, or Target settings.")
        p.remove_fact(operation["id"])
    elif kind == "physical":
        asset = node_id()
        config = deepcopy(operation["config"])
        if not isinstance(config, dict):
            raise ValueError("Physical settings must be an object.")
        config["id"] = asset
        role = nodes[asset]["kind"]
        entities = p.scenario.setdefault("entities", {})
        if role == "satellite":
            entities["satellite"] = [cfg for k, cfg in entity_configs(p.scenario) if k == "satellite" and cfg["id"] != asset] + [config]
        elif role in {"attacker", "ground_station"}:
            if entities.get(role, {}).get("id", asset) != asset:
                raise ValueError("Only one physical asset of this type is supported.")
            entities[role] = config
        else:
            raise ValueError("Enter physical settings on the parent satellite, ground station, or attacker.")
    elif kind == "scenario":
        settings = deepcopy(operation["settings"])
        if not isinstance(settings, dict) or "entities" in settings or "include" in settings:
            raise ValueError("Scenario settings cannot contain an equipment list.")
        p.scenario = {**settings, "entities": p.scenario.get("entities", {})}
    elif kind in {"boundary", "delete_boundary"}:
        boundary_id = operation.get("id") or "b_" + uuid4().hex
        boundaries = p.diagram.setdefault("boundaries", [])
        previous = next((item for item in boundaries if item["id"] == boundary_id), {})
        p.diagram["boundaries"] = [item for item in boundaries if item["id"] != boundary_id]
        if kind == "boundary":
            boundary = {**previous, "id": boundary_id, "label": operation.get("label", previous.get("label", "Trust boundary")),
                        "members": operation.get("members", previous.get("members", []))}
            for field, default in (("x", 40), ("y", 40), ("width", 600), ("height", 360)):
                boundary[field] = finite(operation.get(field, previous.get(field, default)))
            if boundary["width"] < 100 or boundary["height"] < 80 or any(member not in nodes for member in boundary["members"]):
                raise ValueError("Check boundary size and contained elements.")
            p.diagram["boundaries"].append(boundary)
            if operation.get("spatial"):
                dfd.synchronize(p)
    else:
        raise ValueError(f"Unsupported edit command: {kind}")
    return p
