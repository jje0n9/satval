"""Checks required before exporting executable SatVAL input files."""
from __future__ import annotations

from datetime import datetime
import math
from pathlib import Path

from .prolog import ATOM, VARIABLE, parse_term
from .scenario import entity_configs


def validate_project(project, rules: Path, catalog_loader) -> list:
    from .model import DECLARATIONS, GOAL_TARGETS, Issue
    issues = []

    def report(severity, code, message, location=""):
        issues.append(Issue(severity, code, message, location))

    def error(code, message, location=""):
        report("error", code, message, location)

    def warning(code, message, location=""):
        report("warning", code, message, location)

    from satval_rules.contracts import onboard_scope_errors, operating_mode_errors, rf_direction_errors
    for location, code, message in onboard_scope_errors(project.statements):
        error(code, message, location)
    for location, code, message in rf_direction_errors(project.statements):
        error(code, message, location)
    for location, code, message in operating_mode_errors(project.statements):
        error(code, message, location)

    if not isinstance(project.scenario, dict):
        return [Issue("error", "scenario_shape", "Scenario must be a mapping", "scenario")]
    if "include" in project.scenario:
        error("unresolved_include", "Project scenarios must be inline; import legacy include files first", "scenario.include")
    try:
        configs = entity_configs(project.scenario)
    except ValueError as exc:
        return [Issue("error", "entity_shape", str(exc), "scenario.entities")]
    physical_ids = []
    physical_kinds = {}
    for kind, config in configs:
        asset_id = config.get("id")
        if not isinstance(asset_id, str) or not ATOM.fullmatch(asset_id):
            error("asset_id", "Physical entity ID must be a lowercase Prolog atom", f"scenario.{kind}.id")
            continue
        physical_ids.append(asset_id)
        physical_kinds[asset_id] = kind
        if kind == "satellite":
            tle = (config.get("orbit") or {}).get("tle") if isinstance(config.get("orbit", {}), dict) else None
            if not isinstance(tle, dict) or not all(isinstance(tle.get(key), str) and tle[key].strip() for key in ("line1", "line2")):
                error("missing_tle", "Satellite requires TLE line1 and line2", asset_id)
            elif not tle["line1"].startswith("1 ") or not tle["line2"].startswith("2 "):
                error("tle_format", "TLE lines must start with '1 ' and '2 '", asset_id)
    if len(physical_ids) != len(set(physical_ids)):
        error("duplicate_asset", "Physical entity IDs must be unique", "scenario.entities")
    if sum(kind == "attacker" for kind, _ in configs) != 1:
        error("attacker_count", "The current physical engine requires one attacker", "scenario.entities")
    if not any(kind == "satellite" for kind, _ in configs):
        error("satellite_count", "At least one physical satellite is required", "scenario.entities")

    time = project.scenario.get("time", {})
    if not isinstance(time, dict):
        error("time_shape", "Time must be a mapping", "scenario.time")
    else:
        instants = []
        for key in ("start_utc", "end_utc"):
            value = time.get(key)
            try:
                parsed = datetime.fromisoformat(value.replace("Z", "+00:00")) if isinstance(value, str) else None
                if parsed is None or parsed.tzinfo is None:
                    raise ValueError()
                instants.append(parsed)
            except (ValueError, TypeError):
                error("time_value", "Use an ISO timestamp with an explicit UTC offset", f"scenario.time.{key}")
        if len(instants) == 2 and instants[1] <= instants[0]:
            error("time_order", "End time must be after start time", "scenario.time")
        step = time.get("step_seconds", 10)
        try:
            number = float(step)
            integer = int(step)  # Match the existing engine's actual conversion.
            if isinstance(step, bool) or not math.isfinite(number) or number <= 0 or number != integer:
                raise ValueError()
        except (ValueError, TypeError, OverflowError):
            error("time_step", "step_seconds must be a positive integer", "scenario.time.step_seconds")

    for key in ("rf_constraints", "isl_constraints"):
        value = project.scenario.get(key)
        if value is not None and not isinstance(value, dict):
            error("constraints_shape", f"{key} must be a mapping", f"scenario.{key}")
    rf_constraints = project.scenario.get("rf_constraints") or {}
    if isinstance(rf_constraints, dict) and rf_constraints.get("ground_station_attack") is not None:
        if not isinstance(rf_constraints["ground_station_attack"], dict):
            error("constraints_shape", "ground_station_attack must be a mapping", "scenario.rf_constraints")

    frequencies = project.scenario.get("frequency_map", {})
    if not isinstance(frequencies, dict):
        error("frequency_shape", "frequency_map must be a mapping", "scenario.frequency_map")
        frequencies = {}
    for key, value in frequencies.items():
        try:
            if not isinstance(key, str) or not key or not all(c.isalnum() or c == "_" for c in key):
                raise ValueError()
            if isinstance(value, bool) or not math.isfinite(float(value)) or float(value) <= 0:
                raise ValueError()
        except (ValueError, TypeError, OverflowError):
            error("frequency_value", "Frequencies need safe names and positive finite Hz values", f"frequency_map.{key}")

    def check_config(value, location):
        if isinstance(value, dict):
            for key, child in value.items():
                here = f"{location}.{key}"
                if key in {"freq", "uplink_freq", "downlink_freq"} and child is not None and (not isinstance(child, str) or child not in frequencies):
                    error("frequency_reference", f"Unknown frequency: {child}", here)
                if key in {"lat_deg", "lon_deg"} and child is not None:
                    try:
                        bound = 90 if key == "lat_deg" else 180
                        if isinstance(child, bool) or not math.isfinite(float(child)) or not -bound <= float(child) <= bound:
                            raise ValueError()
                    except (ValueError, TypeError, OverflowError):
                        error("coordinate", f"{key} is outside its valid range", here)
                check_config(child, here)
        elif isinstance(value, list):
            for index, child in enumerate(value):
                check_config(child, f"{location}[{index}]")
        elif isinstance(value, float) and not math.isfinite(value):
            error("non_finite", "Non-finite numbers cannot be exported", location)

    check_config(project.scenario, "scenario")
    # Reuse the engine's own field parsers, without writing files or running it.
    if not any(issue.code in {"entity_shape", "asset_id"} for issue in issues):
        from satval_input_generator.scenario import parse_att, parse_gs, parse_sat
        from satval_input_generator.antenna import validate_antennas
        parsers = {"attacker": parse_att, "ground_station": parse_gs, "satellite": parse_sat}
        parsed = []
        for kind, config in configs:
            try:
                parsed.append(parsers[kind](config))
            except (ValueError, TypeError, KeyError, AttributeError) as exc:
                error("engine_config", str(exc), f"scenario.{config.get('id', kind)}")
        if len(parsed) == len(configs):
            try:
                validate_antennas(parsed)
            except ValueError as exc:
                error("antenna_config", str(exc), "scenario.rf.antenna")

    if not isinstance(project.diagram, dict) or not isinstance(project.diagram.get("nodes", {}), dict):
        error("diagram_shape", "diagram.nodes must be a mapping", "diagram")
        return issues
    if not isinstance(project.analysis, dict) or not isinstance(project.analysis.get("target_ids", []), list):
        error("analysis_shape", "analysis.target_ids must be a list", "analysis")
        return issues
    for asset, meta in project.diagram.get("nodes", {}).items():
        if not isinstance(meta, dict):
            error("node_layout", "Node layout must be a mapping", asset)
            continue
        if meta.get("dfd_type", "process") not in {"process", "external_entity", "data_store"}:
            error("dfd_type", "Unsupported DFD node type", asset)
        for key in ("x", "y"):
            value = meta.get(key, 0)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                error("position", "Node position must be finite", f"{asset}.{key}")
    if any(issue.code == "node_layout" for issue in issues):
        return issues
    graph = project.graph()
    node_ids = {node["id"] for node in graph["nodes"]}
    for target in project.analysis.get("target_ids", []):
        if not isinstance(target, str) or target not in node_ids:
            error("target_reference", f"Unknown target: {target}", "analysis.target_ids")
    for asset in project.diagram.get("nodes", {}):
        if asset not in node_ids:
            warning("orphan_layout", "Saved layout has no corresponding model asset", asset)
    for node in graph["nodes"]:
        if project.diagram.get("nodes", {}).get(node["id"], {}).get("model_node") and not node.get("fact_ids"):
            warning("diagram_only_node", "Diagram element has no engine facts; add properties or a parent asset", node["id"])
    boundaries = project.diagram.get("boundaries", [])
    if not isinstance(boundaries, list):
        error("boundary_shape", "boundaries must be a list", "diagram.boundaries")
    else:
        for boundary in boundaries:
            if not isinstance(boundary, dict) or not isinstance(boundary.get("members", []), list):
                error("boundary_shape", "A boundary must be a mapping with a members list", "diagram.boundaries")
                continue
            for member in boundary.get("members", []):
                if not isinstance(member, str) or member not in node_ids:
                    error("boundary_reference", f"Unknown boundary member: {member}", "diagram.boundaries")
    try:
        catalog = catalog_loader(rules)
    except OSError as exc:
        error("rules_file", str(exc), str(rules))
        catalog = {}
    predicate_names = {signature.split("/")[0] for signature in catalog}
    parents = {}
    seen_facts = set()
    for statement in project.statements:
        fact = statement.fact
        if fact is None:
            if statement.opaque:
                warning("opaque_statement", "Unsupported syntax retained verbatim; it is not represented as DFD elements", statement.id)
            continue
        fact.__post_init__()
        if fact.render() in seen_facts:
            warning("duplicate_fact", "Duplicate fact retained", statement.id)
        seen_facts.add(fact.render())
        if fact.predicate == "attackGoal":
            inner = parse_term(fact.arguments[0]) if len(fact.arguments) == 1 else None
            if inner is None:
                error("goal_shape", "attackGoal must contain one predicate term", statement.id)
            elif inner.predicate in predicate_names and inner.signature not in catalog:
                error("goal_arity", f"Goal arity not declared: {inner.signature}", statement.id)
            elif inner.signature not in catalog:
                warning("unknown_goal", f"Goal not declared in selected rules: {inner.signature}", statement.id)
            continue
        if fact.predicate in predicate_names and fact.signature not in catalog:
            error("predicate_arity", f"Arity not declared in selected rules: {fact.signature}", statement.id)
        elif fact.signature not in catalog:
            warning("unknown_predicate", f"Fact retained without a UI mapping: {fact.signature}", statement.id)
        asset_roles = {"_att", "_comp", "_comp1", "_comp2", "_host", "_sat", "_gs", "_node", "_target", "_payload"}
        for role, value in zip(catalog.get(fact.signature, []), fact.arguments):
            if role in asset_roles and ATOM.fullmatch(value) and value not in node_ids:
                warning("unmapped_asset", f"Fact references an asset without a DFD node: {value}", statement.id)
        if any(VARIABLE.fullmatch(arg) for arg in fact.arguments):
            warning("non_ground_fact", "Fact with variables is preserved; it is not a concrete DFD property", statement.id)
        if fact.predicate in DECLARATIONS and len(fact.arguments) == 1:
            asset = fact.arguments[0]
            if asset in physical_kinds and physical_kinds[asset] != DECLARATIONS[fact.predicate]:
                error("asset_kind", "Static and physical asset types disagree", asset)
        if fact.signature == "componentOf/2":
            child, parent = fact.arguments
            if parent not in node_ids:
                error("parent_reference", f"Unknown parent: {parent}", statement.id)
            if child in parents and parents[child] != parent:
                error("multiple_parents", "A component cannot have two parents", child)
            parents[child] = parent
    for child in parents:
        current, visited = child, set()
        while current in parents:
            if current in visited:
                error("containment_cycle", "Component containment is cyclic", child)
                break
            visited.add(current)
            current = parents[current]
    for flow in graph["flows"]:
        if flow["source"] not in node_ids or flow["target"] not in node_ids:
            error("flow_reference", "Flow endpoint does not exist", flow["id"])
    design_flows = [flow for flow in graph["flows"] if flow.get("origin") == "design"]
    if design_flows:
        warning("design_flow", f"{len(design_flows)} design flows are saved in the project, not asserted as physical connectivity", "diagram.flows")
    selected_targets = project.analysis.get("target_ids", [])
    for goal in project.goals:
        inner = parse_term(goal.arguments[0]) if len(goal.arguments) == 1 else None
        if inner is None:
            continue
        for index in GOAL_TARGETS.get(inner.predicate, ()):
            if index >= len(inner.arguments):
                continue
            target = inner.arguments[index]
            if target not in node_ids:
                error("goal_asset_reference", f"Unknown goal target: {target}", "analysis")
            ancestors, current = {target}, target
            while current in parents and parents[current] not in ancestors:
                current = parents[current]
                ancestors.add(current)
            if selected_targets and not ancestors.intersection(selected_targets):
                error("goal_target_mismatch", "Selected target and explicit attackGoal disagree", "analysis")
    if not project.goals:
        warning("missing_goal", "No attackGoal is defined; add one before attack-graph execution", "analysis")
    if not project.entries:
        warning("missing_entry", "No attackerLocated fact is defined; verify initial conditions", "analysis")
    return issues
