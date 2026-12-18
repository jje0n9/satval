"""Explicit public information about a satellite, backed by static.P facts."""
from satval_project.prolog import Fact


GROUPS = [
    {"label": "Design", "items": {
        "software_design": "Software design", "firmware": "Firmware information",
        "crypto": "Cryptographic algorithm design", "data_bus": "Data bus design",
        "thermal": "Thermal-control design", "maneuver_control": "Maneuver and control design",
        "payload": "Payload design", "power": "Power-system design", "fault_management": "Fault-management design",
    }},
    {"label": "Satellite overview", "items": {
        "descriptor_identifiers": "Satellite identifiers", "descriptor_organization": "Related organizations",
        "descriptor_operations": "Operations overview",
    }},
    {"label": "Communications", "items": {"mission": "Public records identifying mission-specific channels"},
     "advanced": {"rf_equipment": "Public equipment specifications", "rf_link": "Public RF-link characteristics", "command": "Public command details"}},
    {"label": "Launch", "items": {"launch_info": "Launch information"}},
    {"label": "Flight-software development", "items": {
        "fsw_dev_environment": "Development-environment material", "fsw_security_testing_tools": "Security-testing tool material",
    }},
    {"label": "Satellite status", "items": {"safe_mode": "Public notice indicating current Safe-mode status"}},
    {"label": "Supply chain", "items": {"business_relationships": "Public supplier, contract, and partner relationships"}},
    {"label": "Mission operations", "items": {
        "mission_conops": "Mission objectives and concept of operations", "mission_constraints": "Operating constraints such as attitude, thermal, and power limits",
        "mission_workload_schedule": "Schedules identifying peak workload or reduced operating margin",
    }},
]
KINDS = {kind for group in GROUPS for section in ("items", "advanced") for kind in group.get(section, {})}


def public_source(fact):
    if fact.signature == "reconSourceAvailable/3":
        # Legal single-quoted atoms in legacy files denote the same Prolog atoms.
        satellite, source, kind = (
            arg[1:-1] if arg.startswith("'") and arg.endswith("'") else arg for arg in fact.arguments
        )
        if source == "open_source" and kind in KINDS:
            return satellite, kind
    return None


def set_public_source(project, satellite, kind, enabled):
    if not isinstance(kind, str) or kind not in KINDS or type(enabled) is not bool:
        raise ValueError("Check the public-source item and its selected state.")
    matches = [s for s in project.facts if public_source(s.fact) == (satellite, kind)]
    if enabled and not matches:
        project.add_fact(Fact("reconSourceAvailable", [satellite, "open_source", kind]).render() + ".")
    for statement in (matches[1:] if enabled else matches):
        project.remove_fact(statement.id)
