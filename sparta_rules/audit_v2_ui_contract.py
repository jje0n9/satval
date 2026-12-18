"""Trace every v2 rule primitive to a DFD, attacker, scenario, or calculation input.

This is a contract audit, not a claim that the legacy SatVAL web editor already
implements the v2 property panels.  The workbook builder consumes its JSON.
"""
from __future__ import annotations

from collections import defaultdict
import json
from pathlib import Path

from sparta_rules.static_generator import PREDICATE_ARITY
from sparta_rules.trace_graph_v2 import atom_parts, conjuncts

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/01a230a3-292e-7120-9d10-c47b92441870"
RULES = OUT / "satval_v2_rule_catalog.json"
SCHEMA = ROOT / "sparta_rules/v2_property_schema.json"

# Predicate -> (input source, reviewed property group, value argument, producer).
# A None value position means the arguments are element/flow IDs, not a menu.
SOURCE = {
    "asset": ("system.assets[*].kind", "node_identity", 1, "DFD"),
    "componentOf": ("system.units[*].asset or settings.attacker.mounted_equipment", "node_identity", None, "DFD or attacker"),
    "role": ("system.units[*].roles", "node_identity", 1, "DFD"),
    "func": ("system.units[*].functions", "process_action", 1, "DFD"),
    "flow": ("system.flows[*].from,to", "flow_topology", None, "DFD"),
    "flowKind": ("system.flows[*].kind", "flow_topology", 1, "DFD"),
    "carries": ("system.flows[*].carries or calculated ground route", "flow_content", 1, "DFD or calculation"),
    "flowProtection": ("system.flows[*].protection", "command_auth", 1, "DFD"),
    "stores": ("system.units[*].stores", "store_inventory", 1, "DFD"),
    "publiclyAvailable": ("system.public_material", "public_artifact", 1, "DFD/public source"),
    "records": ("system.units[*].records", "store_inventory", 2, "DFD"),
    "hasInterface": ("system.units[*].interfaces", "physical_interface", 1, "DFD"),
    "authProcessorFor": ("system.units[*].auth_processor_for", "auth_processor_flow", None, "DFD"),
    "groundRole": ("system.ground_roles", "ground_mission_role", 2, "DFD"),
    "operatedBy": ("system.units[*].operator", "operator_relation", None, "DFD"),
    "toolTargetRole": ("settings.attacker.tool_target_roles", "attacker_initial_tool", 1, "attacker"),
    "credentialScope": ("settings.attacker.credentials", "attacker_initial_credential", 2, "attacker"),
    "groundSessionScope": ("settings.attacker.credentials[*].session_target", "attacker_initial_credential", None, "attacker"),
    "vpnSessionScope": ("legacy static.P session_target", "attacker_initial_credential", None, "attacker"),
    "serviceRightScope": ("settings.attacker.service_rights", "attacker_initial_service_right", 2, "attacker"),
    "supplierAccess": ("settings.attacker.supplier_accesses", "attacker_initial_supplier_access", 2, "attacker"),
    "distinctUnit": ("distinct software module IDs and shared DFD path", "derived_distinct_units", None, "calculation"),
    "initialControl": ("settings.attacker.initial_control", "attacker_equipment", 1, "attacker"),
    "procurementOption": ("settings.attacker.procurement_options", "attacker_procurement", 2, "attacker"),
    "entryPoint": ("settings.entry_points", "scenario_focus", None, "scenario"),
    "initialMode": ("settings.initial_modes", "satellite_start_mode", 1, "scenario"),
    "safeCallable": ("system.units[*].safe_callable", "safe_action", 1, "DFD"),
    "safeModeFeature": ("system.units[*].safe_features or system.flows[*].safe_features", "safe_flow_behavior", 1, "DFD"),
    "scenarioEvent": ("settings.events", "scenario_external_event", 1, "scenario"),
    "link": ("compute_orbit_calculations", "derived_rf_contact", 3, "calculation"),
    "groundPath": ("directed system.flows and shared carries", "derived_ground_path", None, "calculation"),
    "onboardCommandRoute": ("system.flows and declared onboard forwarding", "flow_topology", None, "DFD or calculation"),
    "physicalOpportunity": ("compute_orbit_calculations", "derived_physical_opportunity", 2, "calculation"),
}

FUNC_FIELD = {
    "sensor_function": {"navigation_solution", "pnt_time_sync", "timekeeping", "timing_source_select", "sensor_data_register", "native_actuation"},
    "monitor_log_fdir": {"baseband_monitor", "bus_fault_safing", "commanded_safing", "energy_state_report_write", "fault_publisher_suppression", "local_power_monitor", "missing_health_data_safing", "power_fault_safing", "propulsion_fault_safing", "sensor_fault_safing", "telemetry_suppression", "watchdog_fdir"},
    "update_load": {"boot_image_load", "boot_mode_select", "dsp_chain_load", "flight_binary_patch", "persistent_bitstream", "persistent_calibration", "persistent_software_load", "programmable_logic_load", "software_package_load", "software_update"},
}

ROLE_STENCIL = {
    "adcs": "Space Segment Attitude Control Module Process",
    "authentication": "OS Process; Space Segment Command and Data Handling Module Process",
    "ai_model": "Space Segment Scientific Payload Module Process; Ground Segment Payload Process Module Proces",
    "cdh": "Space Segment Command and Data Handling Module Process",
    "clock": "Space Segment PNT Payload Module Process; Space Segment Command and Data Handling Module Process",
    "com": "Space Segment Communication Module Process",
    "cots_foss": "OS Process; Generic Space System Process",
    "cryptography": "OS Process; Space Segment Command and Data Handling Module Process",
    "early_warning_sensor": "Space Segment Scientific Payload Module Process",
    "eps": "Space Segment Electrical Power Module Process",
    "execution_guard": "OS Process; Space Segment Command and Data Handling Module Process",
    "file_system": "File System",
    "flight_software": "OS Process; Space Segment Command and Data Handling Module Process",
    "ground_sda_processor": "Ground Segment Mission Analysis Module Process",
    "operating_system": "OS Process",
    "payload": "Space Segment Scientific Payload Module Process",
    "pnt_receiver": "Space Segment PNT Payload Module Process",
    "programmable_logic": "Generic Space System Process; OS Process",
    "propulsion": "Space Segment Propulsion Module Process",
    "register_bank": "Space Segment Command and Data Handling Module Process; Generic Space System Process",
    "rideshare_payload": "Space Segment Scientific Payload Module Process",
    "sensor": "Space Segment Scientific Payload Module Process; Space Segment Attitude Control Module Process",
    "sensor_processor": "Space Segment Scientific Payload Module Process; Space Segment Attitude Control Module Process",
    "software_module": "OS Process; Space Segment Command and Data Handling Module Process",
    "space_awareness_sensor": "Space Segment Scientific Payload Module Process",
    "telemetry_handler": "Space Segment Communication Module Process; Space Segment Command and Data Handling Module Process",
    "telemetry_processor": "Space Segment Communication Module Process; Space Segment Command and Data Handling Module Process",
    "virtual_partition": "OS Process",
    "watchdog": "Space Segment Command and Data Handling Module Process; OS Process",
}

FUNC_STENCIL_GROUPS = {
    "Space Segment Communication Module Process": {
        "agc_config", "agc_receive_disable", "backup_receive", "baseband_monitor",
        "command_receive", "contingency_link", "receiver_enable_control", "receiver_mode",
        "software_defined_radio", "telemetry_mode", "telemetry_suppression",
        "telemetry_transmit", "transponder", "rekey"},
    "Space Segment Command and Data Handling Module Process": {
        "autonomous_sequence", "bus_arbitration", "bus_data_export", "bus_fault_safing",
        "command_dispatch_update", "command_route_update", "commanded_safing",
        "configuration_write", "data_export", "fault_publisher_suppression",
        "encryption_control",
        "finite_bus_queue", "finite_command_queue", "hardware_control",
        "high_fanout_subscribers", "lock_mode", "maintenance_command",
        "missing_health_data_safing", "persistent_software_load",
        "rapid_schedule_recompute", "propulsion_fault_safing", "software_package_load", "software_update",
        "watchdog_fdir", "whitelist_control"},
    "OS Process": {
        "boot_image_load", "bus_arbitration", "configuration_write", "dsp_chain_load",
        "flight_binary_patch", "hardware_control", "maintenance_command",
        "management_payload_execution",
        "persistent_bitstream", "persistent_calibration", "persistent_software_load",
        "programmable_logic_load", "seu_sensitive", "software_package_load",
        "software_update", "whitelist_control"},
    "Boot Loader": {"boot_image_load", "boot_mode_select", "persistent_software_load",
                    "software_package_load"},
    "Space Segment Attitude Control Module Process": {
        "configuration_write", "native_actuation", "repeated_trim", "sensor_data_register",
        "sensor_fault_safing"},
    "Space Segment Thermal Control Module Process": {
        "configuration_write", "sensor_data_register", "sensor_fault_safing"},
    "Space Segment Propulsion Module Process": {
        "configuration_write", "native_actuation", "pressure_sensor_value_write",
        "propulsion_fault_safing", "propulsion_safety_limit", "repeated_trim"},
    "Space Segment Electrical Power Module Process": {
        "configuration_write", "energy_state_report_write", "local_power_monitor",
        "power_fault_safing", "power_safety_limit"},
    "Space Segment PNT Payload Module Process": {
        "configuration_write", "navigation_solution", "pnt_time_sync", "timekeeping",
        "timing_source_select"},
    "Space Segment Scientific Payload Module Process": {
        "configuration_write", "data_export", "dsp_chain_load", "hardware_control",
        "persistent_calibration", "sensor_data_register", "software_package_load"},
    "Space Segment RPOD Module Process": {
        "configuration_write", "native_actuation", "navigation_solution", "sensor_data_register"},
    "Ground Segment Transmission and Reception Module Process": {
        "baseband_monitor", "command_receive", "telemetry_transmit", "transponder"},
    "Ground Segment Tracking and Ranging Module Process": {
        "navigation_solution", "timekeeping", "timing_source_select"},
    "Ground Segment Command Module Process": {
        "command_dispatch_update", "command_route_update", "configuration_write",
        "maintenance_command", "user_task_forward"},
    "Ground Segment Payload Process Module Proces": {"data_export", "user_task_forward"},
    "Ground Segment Mission Analysis Module Process": {
        "autonomous_sequence", "rapid_schedule_recompute", "user_task_forward"},
    "Ground Segment Access Terminal Module Process": {
        "user_task_forward", "command_receive", "control_plane_input"},
    "User Segment Transmission and Reception Module Process": {
        "management_payload_execution", "user_task_forward"},
}


def _field(pred: str, args: list[str]) -> str:
    if pred == "func" and len(args) > 1:
        for field, values in FUNC_FIELD.items():
            if args[1] in values:
                return field
    if pred == "flowProtection" and len(args) > 1:
        return "bus_integrity" if args[1] in {"bus_source_auth", "partition_isolation"} else "command_auth"
    return SOURCE[pred][1]


def _stencils(field: str, schema: dict, pred: str, args: list[str]) -> str:
    if pred == "asset":
        kind = args[1] if len(args) > 1 else ""
        return {"satellite": "위성 영역", "partner": "Generic External Entity 협력기관 영역",
                "supplier": "Generic External Entity 공급기관 영역",
                "user_segment": "User Segment Transmission and Reception Module Process 소속 영역"}.get(kind, "DFD 영역")
    if pred == "role" and len(args) > 1 and args[1] in ROLE_STENCIL:
        return ROLE_STENCIL[args[1]]
    if pred == "groundRole":
        return "지상국 영역과 위성 영역의 임무 관계 패널"
    if pred == "publiclyAvailable":
        return "위성 영역의 공개 자료 패널"
    if pred == "func" and len(args) > 1:
        value = args[1]
        if value == "data_forward":
            return ("Generic Space System Process; Ground Segment Access Terminal "
                    "Module Process; User Segment Transmission and Reception Module Process")
        specific = [name for name, values in FUNC_STENCIL_GROUPS.items() if value in values]
        assert specific, f"Function {value} needs a reviewed stencil mapping"
        return "; ".join(["Generic Space System Process"] + specific)
    names = [row["stencil"] for row in schema["stencils"] if field in row["field_groups"]]
    if pred == "stores":
        names = ["Generic Space System Data Store", "File System", "Database"]
    if pred == "initialMode":
        return "위성 영역의 시작 모드"
    if pred in {"entryPoint", "scenarioEvent", "initialControl", "procurementOption", "credentialScope", "groundSessionScope", "vpnSessionScope", "serviceRightScope", "supplierAccess", "toolTargetRole"}:
        return "DFD 밖의 시나리오 또는 공격자 가정 탭"
    if pred == "physicalOpportunity":
        return "DFD 대상 요소 + 공격자 자원 + 시나리오 기하 계산"
    if pred == "link":
        return "DFD 흐름 + 시나리오 접촉 계산"
    if pred == "groundPath":
        return "방향 있는 DFD 데이터 흐름과 중간 전달 기능"
    if pred == "distinctUnit":
        return "서로 다른 위성 소프트웨어 요소 ID와 연결된 버스 또는 공유 파일 흐름"
    if not names:
        return "관련 DFD 요소 또는 시나리오 입력"
    if len(names) > 7:
        return "; ".join(names[:7]) + f" 외 {len(names)-7}개"
    return "; ".join(names)


def main() -> None:
    rules = json.loads(RULES.read_text(encoding="utf-8"))
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    assert set(SOURCE) == set(PREDICATE_ARITY)
    assert set(ROLE_STENCIL) == {a[1][1] for r in rules for atom in conjuncts(r["body"])
                                 if (a := atom_parts(atom))[0] == "role" and a[1][1][0].islower()}
    field_ids = {row["id"] for row in schema["fields"]}
    usage = []
    groups = defaultdict(lambda: {"rule_ids": set(), "atoms": set(), "count": 0})
    attacker_type_consumers = defaultdict(set)
    ground_route_consumers = set()
    record_kind_consumers = defaultdict(set)
    for rule in rules:
        for atom in conjuncts(rule["body"]):
            pred, args = atom_parts(atom)
            if pred == "attackerControls" and len(args) == 2 and args[1][0].islower():
                attacker_type_consumers[args[1]].add(rule["id"])
            if pred == "groundPath":
                ground_route_consumers.add(rule["id"])
            if pred == "records" and len(args) == 3 and args[2][0].islower():
                record_kind_consumers[args[2]].add(rule["id"])
            if pred not in SOURCE:
                continue
            assert len(args) == PREDICATE_ARITY[pred], (rule["id"], atom)
            source, _, pos, producer = SOURCE[pred]
            field = _field(pred, args)
            assert field in field_ids, (pred, field)
            value = args[pos] if pos is not None and len(args) > pos and args[pos][0].islower() else "(element or flow ID)"
            if pred == "flowProtection":
                value = "/".join(args[1:])
            stencils = _stencils(field, schema, pred, args)
            status = "calculation required" if producer == "calculation" else "v2 JSON producer exists; web editor not connected"
            if pred == "link" and "environment_signal" in rule["body"]:
                status = "blocked: dedicated PNT receiver signal calculation missing"
            if pred == "physicalOpportunity" and value == "sensor_field_of_view":
                status = "blocked: sensor pointing and field of view calculation missing"
            row = {"rule_id": rule["id"], "tech_id": rule["tech"], "atom": atom,
                   "predicate": pred, "value": value, "property": field,
                   "source": source, "producer": producer, "stencils": stencils,
                   "status": status}
            usage.append(row)
            group = groups[(pred, value, field, status)]
            group["rule_ids"].add(rule["id"])
            group["atoms"].add(atom)
            group["count"] += 1
    grouped = []
    for (pred, value, field, status), group in sorted(groups.items()):
        sample = next(row for row in usage if row["predicate"] == pred and row["value"] == value and row["property"] == field and row["status"] == status)
        grouped.append({**{key: sample[key] for key in ("predicate", "value", "property", "source", "producer", "stencils", "status")},
                        "occurrences": group["count"], "rule_ids": sorted(group["rule_ids"])})
    # A derived attackerControls/2 literal hides the initialControl/2 type
    # choice behind V2-0001. These values still need a real attacker menu.
    for value, rule_ids in sorted(attacker_type_consumers.items()):
        if any(r["predicate"] == "initialControl" and r["value"] == value for r in grouped):
            continue
        grouped.append({"predicate": "initialControl", "value": value,
                        "property": "attacker_equipment", "source": "settings.attacker.initial_control or procurement_options",
                        "producer": "attacker", "stencils": "DFD 밖의 공격자 가정 탭",
                        "status": "derived attackerControls consumer; initial or procurement OR",
                        "occurrences": 0, "rule_ids": sorted(rule_ids)})
    for value, rule_ids in sorted(record_kind_consumers.items()):
        if any(r["predicate"] == "stores" and r["value"] == value for r in grouped):
            continue
        grouped.append({"predicate": "stores", "value": value,
                        "property": "store_inventory", "source": "system.units[*].stores",
                        "producer": "DFD", "stencils": "Generic Space System Data Store; File System; Database",
                        "status": "required support for records/3", "occurrences": 0,
                        "rule_ids": sorted(rule_ids)})
    if ground_route_consumers:
        grouped.extend([
            {"predicate": "flowKind", "value": "ground_to_ground or user_io",
             "property": "flow_topology", "source": "system.flows[*].kind", "producer": "DFD",
             "stencils": "Ground to Ground Communication; User IO; Generic Space System Data Flow",
             "status": "required support for computed groundPath", "occurrences": 0,
             "rule_ids": sorted(ground_route_consumers)},
            {"predicate": "func", "value": "data_forward",
             "property": "process_action", "source": "system.units[*].functions", "producer": "DFD",
             "stencils": "Generic Space System Process; Ground Segment Access Terminal Module Process",
             "status": "required only for intermediate ground route hops", "occurrences": 0,
             "rule_ids": sorted(ground_route_consumers)},
        ])
    grouped.sort(key=lambda r: (r["predicate"], r["value"], r["property"]))
    report = {"rules": len(rules), "primitive_signatures": len(SOURCE), "primitive_occurrences": len(usage),
              "grouped_inputs": len(grouped), "legacy_web_editor_connected": False,
              "note": "v2 static JSON producer exists; the current web editor emits the old SatVAL schema",
              "grouped": grouped, "usage": usage}
    (OUT / "v2_ui_static_contract.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Audited {len(rules)} rules, {len(usage)} primitive occurrences, {len(grouped)} grouped inputs")


if __name__ == "__main__":
    main()
