"""Native spacecraft functions selected in the DFD. Facts are scoped to their provider."""
from collections import defaultdict

from satval_project.inventory import atom
from satval_project.prolog import Fact


FUNCTIONS = {
    "data_export": "Data export",
    "relay": "Communications relay",
    "fault_response": "Fault response",
    "tasking": "Mission tasking",
    "pointing": "Attitude pointing",
}
TEMPLATE_DEFAULTS = {"adcs": "pointing", "isl_router": "relay"}


def spacecraft_owners(nodes):
    """Follow asset containment, including nested components, never visual boundaries."""
    nodes = {node["id"]: node for node in nodes}
    owners = {}
    for component, node in nodes.items():
        parent = node.get("parent_id")
        seen = {component}
        while parent in nodes and parent not in seen:
            host = nodes[parent]
            if host["kind"] == "satellite":
                owners[component] = parent
                break
            if host["kind"] in {"ground_station", "attacker"}:
                break
            seen.add(parent)
            parent = host.get("parent_id")
    return owners


def function_rows(project):
    for statement in project.facts:
        if statement.fact.signature == "onboardFunction/3":
            satellite, component, function = map(atom, statement.fact.arguments)
            yield satellite, component, function, statement


def set_function(project, satellite, component, function, enabled):
    if not satellite or not isinstance(function, str) or function not in FUNCTIONS or type(enabled) is not bool:
        raise ValueError("Check the satellite component and onboard function.")
    matches = [s for sat, comp, name, s in function_rows(project)
               if (sat, comp, name) == (satellite, component, function)]
    if enabled and not matches:
        project.add_fact(Fact("onboardFunction", [satellite, component, function]).render() + ".")
    for statement in matches[1:] if enabled else matches:
        project.remove_fact(statement.id)


def move_functions(project, old_owners, new_owners):
    """Keep selections on an unassigned node, but emit facts only on board a spacecraft."""
    rows = defaultdict(list)
    for sat, comp, function, statement in function_rows(project):
        rows[sat, comp].append((function, statement))
    for component in sorted(old_owners.keys() | new_owners.keys()):
        old, new = old_owners.get(component), new_owners.get(component)
        if old == new:
            continue
        meta = project.diagram["nodes"].setdefault(component, {})
        selected = set(meta.pop("pending_onboard_functions", []))
        for function, statement in rows[old, component]:
            selected.add(function)
            project.remove_fact(statement.id)
        if new:
            existing = {function for function, _ in rows[new, component]}
            for function in sorted(selected - existing):
                project.add_fact(Fact("onboardFunction", [new, component, function]).render() + ".")
        elif selected:
            meta["pending_onboard_functions"] = sorted(selected)
