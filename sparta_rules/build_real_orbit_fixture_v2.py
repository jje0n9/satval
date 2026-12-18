"""Build an explicit DFD and scenario fixture for eight IMP rule paths.

This is a reproducible example configuration, not a model of an actual mission.
Its RF facts must be produced by compute_orbit_calculations, never copied from
the earlier rule-test fixtures.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/01a230a3-292e-7120-9d10-c47b92441870/v2_real_orbit"


def unit(name, asset, *, roles=(), functions=(), stores=(), records=()):
    result = {"id": name, "asset": asset}
    if roles:
        result["roles"] = list(roles)
    if functions:
        result["functions"] = list(functions)
    if stores:
        result["stores"] = [{"kind": kind, "subject": "sat_main"} for kind in stores]
    if records:
        result["records"] = [{"flow": flow, "kind": kind} for flow, kind in records]
    return result


def flow(name, src, dst, kind, *content, band=None):
    result = {"id": name, "from": src, "to": dst, "kind": kind, "carries": list(content)}
    if band:
        result.update(band=band, medium="rf")
    return result


def model() -> tuple[dict, dict]:
    system = {
        "assets": [
            {"id": "user_segment", "kind": "user_segment"},
            {"id": "mission_gs", "kind": "ground_station"},
            {"id": "sat_main", "kind": "satellite"},
            {"id": "supplier", "kind": "supplier"},
        ],
        "units": [
            unit("user_terminal", "user_segment"),
            unit("gateway", "user_segment", functions=["data_forward"]),
            unit("gs_comms", "mission_gs"),
            unit("history_store", "mission_gs",
                 stores=["accepted_data_export_command"],
                 records=[("uplink_main", "accepted_data_export_command")]),
            unit("supplier_store", "supplier", stores=["software_dependency"]),
            unit("sat_comms", "sat_main", roles=["com"],
                 functions=["command_receive", "telemetry_transmit"]),
            unit("exporter", "sat_main", functions=["data_export"]),
            unit("propulsion", "sat_main", roles=["propulsion"],
                 functions=["configuration_write", "propulsion_safety_limit"]),
            unit("fdir", "sat_main", functions=["propulsion_fault_safing"]),
            unit("eps", "sat_main", roles=["eps"], functions=["configuration_write"]),
            unit("payload", "sat_main", roles=["payload"], functions=["configuration_write"]),
            unit("clock", "sat_main", roles=["clock"], functions=["configuration_write"]),
            unit("loader", "sat_main", functions=["software_package_load"]),
        ],
        "flows": [
            flow("user_command", "user_terminal", "gateway", "user_io", "command"),
            flow("gateway_command", "gateway", "gs_comms", "ground_to_ground", "command"),
            flow("archive_read", "user_terminal", "history_store", "ground_to_ground",
                 "accepted_data_export_command"),
            flow("supplier_write", "user_terminal", "supplier_store", "ground_to_ground",
                 "software_dependency"),
            flow("uplink_main", "gs_comms", "sat_comms", "uplink", "command", band="KU_up"),
            flow("downlink_main", "sat_comms", "gs_comms", "downlink",
                 "payload_science", "telemetry", band="KU_dn"),
            flow("export_feed", "exporter", "sat_comms", "intra_segment", "payload_science"),
            flow("prop_command", "sat_comms", "propulsion", "intra_segment", "command"),
            flow("eps_command", "sat_comms", "eps", "intra_segment", "command"),
            flow("payload_command", "sat_comms", "payload", "intra_segment", "command"),
            flow("clock_command", "sat_comms", "clock", "intra_segment", "command"),
            flow("prop_status", "propulsion", "fdir", "intra_segment", "status_event"),
        ],
        "ground_roles": [{"station": "mission_gs", "satellite": "sat_main", "role": "primary"}],
    }
    stencil_for_unit = {
        "user_terminal": "User Segment Transmission and Reception Module Process",
        "gateway": "Generic Space System Process",
        "gs_comms": "Ground Segment Transmission and Reception Module Process",
        "history_store": "Database",
        "supplier_store": "File System",
        "sat_comms": "Space Segment Communication Module Process",
        "exporter": "Space Segment Command and Data Handling Module Process",
        "propulsion": "Space Segment Propulsion Module Process",
        "fdir": "Space Segment Command and Data Handling Module Process",
        "eps": "Space Segment Electrical Power Module Process",
        "payload": "Space Segment Scientific Payload Module Process",
        "clock": "Space Segment PNT Payload Module Process",
        "loader": "Boot Loader",
    }
    stencil_for_flow = {
        "user_io": "User IO",
        "ground_to_ground": "Ground to Ground Communication",
        "uplink": "Uplink or Downlink Communication",
        "downlink": "Uplink or Downlink Communication",
        "intra_segment": "Intra Segment Link",
    }
    for item in system["units"]:
        item["stencil"] = stencil_for_unit[item["id"]]
    for item in system["flows"]:
        item["stencil"] = stencil_for_flow[item["kind"]]
    settings = {
        "entry_points": ["user_terminal"],
        "initial_modes": {"sat_main": "operational"},
        "station_operations": [{"station": "mission_gs", "satellite": "sat_main",
                                "start_utc": "2026-05-14T00:00:00Z",
                                "end_utc": "2026-05-14T12:00:00Z"}],
        "attacker": {
            "initial_control": [
                {"id": "read_credential", "type": "credential"},
                {"id": "command_credential", "type": "credential"},
                {"id": "supplier_credential", "type": "credential"},
                {"id": "rf_transmitter", "type": "rf_transmitter", "bands": ["KU_up"]},
                {"id": "rf_receiver", "type": "rf_receiver", "bands": ["KU_dn"]},
                {"id": "jammer", "type": "jammer", "bands": ["KU_up"]},
            ],
            "credentials": [
                {"resource": "read_credential", "service": "history_store", "use": "read"},
                {"resource": "command_credential", "service": "gs_comms", "use": "command"},
                {"resource": "supplier_credential", "service": "supplier_store", "use": "write"},
            ],
        },
        "attacker_rf_targets": [
            {"resource": "rf_transmitter", "flow": "uplink_main"},
            {"resource": "rf_receiver", "flow": "downlink_main"},
            {"resource": "jammer", "flow": "uplink_main"},
        ],
    }
    return system, settings


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    system, settings = model()
    schema = json.loads((ROOT / "sparta_rules/v2_property_schema.json").read_text(encoding="utf-8"))
    stencil_names = {row["stencil"] for row in schema["stencils"]}
    choices = schema["choice_catalog"]
    for item in system["units"]:
        stencil = item["stencil"]
        assert stencil in stencil_names, (item["id"], stencil)
        allowed_functions = choices["functions_by_stencil"].get(stencil, [])
        allowed_roles = choices["roles_by_stencil"].get(stencil, [])
        assert set(item.get("functions", [])) <= set(allowed_functions), (item["id"], "functions")
        assert set(item.get("roles", [])) <= set(allowed_roles), (item["id"], "roles")
        for record in item.get("stores", []):
            assert record["kind"] in choices["data_kinds"], (item["id"], record["kind"])
    for item in system["flows"]:
        assert item["stencil"] in stencil_names, item["id"]
        assert item["kind"] in choices["flow_kinds"], item["id"]
        assert set(item["carries"]) <= set(choices["data_kinds"]), item["id"]
    assert set(settings["initial_modes"].values()) <= set(choices["initial_modes"])
    assert {r["type"] for r in settings["attacker"]["initial_control"]} <= set(choices["attacker_resource_types"])
    (OUT / "system.json").write_text(json.dumps(system, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for mode in ("operational", "pre_launch"):
        scoped = {**settings, "initial_modes": {"sat_main": mode}}
        (OUT / f"settings_{mode}.json").write_text(
            json.dumps(scoped, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote explicit system and two scenario settings to {OUT}")


if __name__ == "__main__":
    main()
