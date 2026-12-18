"""Create the concrete v2 stencil property contract from reviewed rule values."""
from __future__ import annotations

from collections import defaultdict
import json
from pathlib import Path

from sparta_rules.audit_v2_ui_contract import FUNC_STENCIL_GROUPS, ROLE_STENCIL, _field
from sparta_rules.static_generator import FLOW_KINDS
from sparta_rules.trace_graph_v2 import atom_parts, conjuncts

ROOT = Path(__file__).resolve().parents[1]
PREVIOUS = ROOT / "tmp/sparta-xlsx-review-20261202/static-schema-v3.json"
RULES = ROOT / "outputs/01a230a3-292e-7120-9d10-c47b92441870/satval_v2_rule_catalog.json"
OUTPUT = ROOT / "sparta_rules/v2_property_schema.json"

MONITOR_STENCILS = {
    "Space Segment Communication Module Process",
    "Space Segment Attitude Control Module Process",
    "Space Segment Thermal Control Module Process",
    "Space Segment Propulsion Module Process",
    "Space Segment Electrical Power Module Process",
    "Ground Segment Transmission and Reception Module Process",
}
SAFE_STENCILS = {
    "Generic Space System Process", "OS Process", "Boot Loader",
    "Space Segment Propulsion Module Process",
}
FLOW_SAFE_STENCILS = {
    "Generic Space System Data Flow", "Uplink or Downlink Communication",
    "Crosslink Communication",
}


def main() -> None:
    schema = json.loads(PREVIOUS.read_text(encoding="utf-8"))
    credential_field = next(f for f in schema["fields"] if f["id"] == "attacker_initial_credential")
    credential_field["rule"] = "Scope a login to its named service. A ground gateway login can optionally name the management segment covered by its session."
    rows = json.loads(RULES.read_text(encoding="utf-8"))
    stencils = {item["stencil"]: item for item in schema["stencils"]}
    for name in MONITOR_STENCILS:
        stencils[name]["field_groups"].append("monitor_log_fdir")
    for name in SAFE_STENCILS:
        stencils[name]["field_groups"].append("safe_action")
    stencils["Space Segment Communication Module Process"]["field_groups"].append("physical_interface")
    for item in schema["stencils"]:
        name = item["stencil"]
        if name in FLOW_SAFE_STENCILS:
            item["field_groups"].append("safe_flow_behavior")
        if "Process" in name or name == "Boot Loader":
            item["field_groups"].append("operator_relation")
        item["field_groups"] = list(dict.fromkeys(item["field_groups"]))
    schema["fields"].extend([
        {"id": "safe_flow_behavior", "location": "command/downlink flow properties",
         "control": "contextual multi-select", "choices": ["reduced_protection", "reduced_telemetry"],
         "rule": "Show only on a selected command or downlink flow; this is not a satellite-wide Safe switch."},
        {"id": "operator_relation", "location": "process properties in a third-party asset",
         "control": "optional picker of a drawn operator asset",
         "choices": "a drawn partner or operator group",
         "rule": "Show when the component's operating entity differs from its containing satellite."},
    ])
    by_predicate = defaultdict(set)
    for row in rows:
        for atom in conjuncts(row["body"]):
            pred, args = atom_parts(atom)
            if pred in {"role", "func", "carries", "stores", "records", "publiclyAvailable",
                        "safeCallable", "safeModeFeature", "hasInterface", "scenarioEvent",
                        "physicalOpportunity", "attackerControls", "procurementOption", "flowProtection"}:
                for value in args[1:]:
                    if value and value[0].islower():
                        by_predicate[pred].add(value)
    # data_forward is the shared ground-route capability already exposed on
    # the generic, access-terminal and user-terminal stencils below.
    functions = (by_predicate["func"] - {"data_forward"}) | {"management_payload_execution"}
    assert functions == set().union(*FUNC_STENCIL_GROUPS.values())
    role_by_stencil = defaultdict(set)
    for role, names in ROLE_STENCIL.items():
        for name in names.split("; "):
            assert name in stencils, (role, name)
            role_by_stencil[name].add(role)
    role_by_stencil["Generic Space System Process"].update(ROLE_STENCIL)
    function_by_stencil = {name: sorted(values) for name, values in FUNC_STENCIL_GROUPS.items()}
    function_by_stencil["Generic Space System Process"] = sorted(functions | {"data_forward"})
    function_by_stencil["Ground Segment Access Terminal Module Process"] = sorted(
        set(function_by_stencil["Ground Segment Access Terminal Module Process"]) | {"data_forward"})
    function_by_stencil["User Segment Transmission and Reception Module Process"] = sorted(
        set(function_by_stencil["User Segment Transmission and Reception Module Process"]) | {"data_forward"})
    for name, values in function_by_stencil.items():
        assert name in stencils
        assert values
        for value in values:
            assert _field("func", ["Unit", value]) in stencils[name]["field_groups"], (name, value)
    schema["status"] = "v2 concrete input contract; UI implementation pending"
    schema["version"] = 4
    schema["source_schema"] = str(PREVIOUS.relative_to(ROOT))
    schema["choice_catalog"] = {
        "functions_by_stencil": function_by_stencil,
        "roles_by_stencil": {name: sorted(values) for name, values in role_by_stencil.items()},
        "flow_kinds": sorted(FLOW_KINDS),
        "data_kinds": sorted(by_predicate["carries"] | by_predicate["stores"] |
                             by_predicate["records"] | by_predicate["publiclyAvailable"]),
        "attacker_resource_types": sorted(by_predicate["attackerControls"] | by_predicate["procurementOption"] | {"wiper"}),
        "safe_callable": sorted(by_predicate["safeCallable"]),
        "safe_flow_behavior": sorted(by_predicate["safeModeFeature"]),
        "interfaces": sorted(by_predicate["hasInterface"]),
        "scenario_events": sorted(by_predicate["scenarioEvent"] | {"test_access", "docking_approach"}),
        "physical_requests": sorted(by_predicate["physicalOpportunity"]),
        "flow_protection_features": ["source_auth", "bus_source_auth", "partition_isolation", "content_encryption"],
        "initial_modes": ["pre_launch", "operational", "safe"],
        "ground_roles": ["primary", "backup", "provider"],
    }
    schema["calculation_inputs"] = {
        "rf_contact": ["orbit_scenario.time", "orbit_scenario.satellites", "orbit_scenario.ground_stations",
                       "orbit_scenario.attacker", "settings.station_operations", "settings.attacker_rf_targets"],
        "physical_opportunity": ["settings.physical_requests.resource", "settings.physical_requests.target",
                                 "settings.physical_requests.kind", "settings.physical_requests.location",
                                 "settings.physical_requests.max_range_km",
                                 "settings.physical_requests.required_interface",
                                 "settings.physical_requests.pointing_target",
                                 "settings.physical_requests.max_relative_speed_km_s",
                                 "settings.attacker.mounted_equipment", "settings.events"],
        "directed_ground_route": ["system.flows", "system.units.functions.data_forward"],
        "onboard_command_route": ["system.flows[*].command_routes", "system.flows[*].carries",
                                  "system.units[*].asset", "system.units[*].functions.data_forward"],
        "note": "These are inputs to derived facts, not extra MulVAL primitives or per-window graph nodes.",
    }
    schema["unavailable_models"] = {
        "environment_signal_pnt_contact": {
            "rule_ids": ["V2-0286", "V2-0297"],
            "reason": "TT&C uplink RF profile cannot verify PNT receiver signal compatibility",
            "ui_behavior": "show the PNT flow, but do not emit attacker link/4 until a dedicated PNT profile is calculated",
        },
        "sensor_field_of_view": {
            "rule_ids": ["V2-0287"],
            "reason": "range and line of sight do not establish sensor boresight and angular field of view",
            "ui_behavior": "show sensor and decoy assumptions, but do not emit physicalOpportunity/3 until pointing is calculated",
        },
        "optical_contact": {
            "rule_ids": [],
            "reason": "optical pointing calculation is not implemented",
            "ui_behavior": "preserve drawn optical flows; do not emit link/4",
        },
    }
    fields = {item["id"] for item in schema["fields"]}
    for item in schema["stencils"]:
        assert set(item["field_groups"]) <= fields, item["stencil"]
    OUTPUT.write_text(json.dumps(schema, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(schema['stencils'])} stencils, {len(schema['fields'])} field groups, "
          f"{len(functions)} rule function values plus data_forward to {OUTPUT}")


if __name__ == "__main__":
    main()
