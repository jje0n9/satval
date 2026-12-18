"""Verify that newly used PNT and physical primitive facts can be emitted."""
from __future__ import annotations

from sparta_rules.static_generator import generate_static


def main():
    system = {
        "assets": [{"id": "sat1", "kind": "satellite"},
                   {"id": "navsource", "kind": "environment"}],
        "units": [{"id": "pnt1", "asset": "sat1", "roles": ["pnt_receiver"]},
                  {"id": "sensor1", "asset": "sat1", "roles": ["sensor"]}],
        "flows": [{"id": "pntf", "from": "navsource", "to": "pnt1",
                   "kind": "environment_signal", "carries": ["pnt"], "band": "l1"}],
    }
    settings = {
        "attacker": {"initial_control": [{"id": "spoofer1", "type": "pnt_spoofer", "bands": ["l1"]},
                                         {"id": "laser1", "type": "laser_hpm"}]},
        "entry_points": [], "initial_modes": {"sat1": "operational"},
    }
    calculations = {
        "attacker_links": [{"resource": "spoofer1", "flow": "pntf",
                            "capability": "rf_signal", "evidence": {"fixture": "verified"}}],
        "physical": [{"resource": "laser1", "target": "sensor1",
                      "kind": "laser_exposure", "evidence": {"fixture": "verified"}}],
    }
    facts = generate_static(system, settings, calculations)
    assert facts.has("link", "spoofer1", "pnt1", "pntf", "rf_signal")
    assert facts.has("physicalOpportunity", "laser1", "sensor1", "laser_exposure")
    assert facts.has("flowKind", "pntf", "environment_signal")
    assert facts.has("carries", "pntf", "pnt")
    propulsion_system = {
        "assets": [{"id": "gs1", "kind": "ground_station"},
                   {"id": "sat2", "kind": "satellite"}],
        "units": [
            {"id": "cmd1", "asset": "gs1"},
            {"id": "gtx1", "asset": "gs1"},
            {"id": "com1", "asset": "sat2", "roles": ["com"],
             "functions": ["command_receive"]},
            {"id": "prop1", "asset": "sat2", "roles": ["propulsion"],
             "functions": ["configuration_write", "propulsion_safety_limit"]},
            {"id": "fdir1", "asset": "sat2",
             "functions": ["propulsion_fault_safing"]},
        ],
        "flows": [
            {"id": "cmdroute", "from": "cmd1", "to": "gtx1",
             "kind": "ground_to_ground", "carries": ["command"]},
            {"id": "uplink2", "from": "gtx1", "to": "com1",
             "kind": "uplink", "carries": ["command"]},
            {"id": "intcmd2", "from": "com1", "to": "prop1",
             "kind": "intra_segment", "carries": ["command"]},
            {"id": "status2", "from": "prop1", "to": "fdir1",
             "kind": "intra_segment", "carries": ["status_event"]},
        ],
        "ground_roles": [{"station": "gs1", "satellite": "sat2", "role": "primary"}],
    }
    propulsion_settings = {
        "entry_points": ["cmd1"], "initial_modes": {"sat2": "operational"},
        "attacker": {"initial_control": [{"id": "cred2", "type": "credential"}],
                     "credentials": [{"resource": "cred2", "service": "cmd1",
                                      "use": "command"}]},
        "goal": {"target": "sat2", "technique": "IMP-0008"},
    }
    propulsion_facts = generate_static(propulsion_system, propulsion_settings,
        {"links": {"uplink2": {"capabilities": ["rf_frame"],
                                 "evidence": {"fixture": "verified"}}}})
    assert propulsion_facts.has("func", "prop1", "propulsion_safety_limit")
    assert propulsion_facts.has("func", "fdir1", "propulsion_fault_safing")
    assert propulsion_facts.has("flow", "status2", "prop1", "fdir1")
    assert propulsion_facts.has("carries", "status2", "status_event")
    assert propulsion_facts.has("link", "gtx1", "com1", "uplink2", "rf_frame")
    assert propulsion_facts.has("groundPath", "cmd1", "gtx1", "cmdroute")
    bridge_system = {
        "assets": [{"id": "sat3", "kind": "satellite"},
                   {"id": "gs3", "kind": "ground_station"},
                   {"id": "supplier3", "kind": "supplier"}],
        "units": [
            {"id": "gtx3", "asset": "gs3"},
            {"id": "grx3", "asset": "gs3"},
            {"id": "com3", "asset": "sat3", "roles": ["com"]},
            {"id": "auth3", "asset": "sat3", "interfaces": ["em_exposure"],
             "auth_processor_for": ["up3"]},
            {"id": "rec3", "asset": "sat3",
             "stores": [{"kind": "accepted_command_pdu", "subject": "sat3"}],
             "records": [{"kind": "accepted_command_pdu", "flow": "up3"}]},
            {"id": "cdh3", "asset": "sat3", "roles": ["cdh"]},
            {"id": "pay3", "asset": "sat3", "roles": ["payload"]},
            {"id": "busctl3", "asset": "sat3",
             "functions": ["bus_arbitration"], "interfaces": ["test_debug"]},
            {"id": "pkg3", "asset": "supplier3",
             "stores": [{"kind": "update_package", "subject": "sat3"}]},
            {"id": "moda3", "asset": "sat3", "roles": ["software_module"],
             "functions": ["software_package_load"]},
            {"id": "modb3", "asset": "sat3", "roles": ["software_module"],
             "functions": ["software_package_load"]},
        ],
        "flows": [
            {"id": "up3", "from": "gtx3", "to": "com3", "kind": "uplink",
             "carries": ["command"], "protection": {"source_auth": "used"}},
            {"id": "echo3", "from": "rec3", "to": "com3", "kind": "intra_segment",
             "carries": ["accepted_command_pdu"]},
            {"id": "down3", "from": "com3", "to": "grx3", "kind": "downlink",
             "carries": ["accepted_command_pdu"]},
            {"id": "cb3", "from": "com3", "to": "cdh3", "kind": "intra_segment",
             "carries": ["command"]},
            {"id": "pb3", "from": "cdh3", "to": "pay3", "kind": "intra_segment",
             "carries": ["command"]},
            {"id": "pkgflowa3", "from": "pkg3", "to": "moda3", "kind": "generic",
             "carries": ["update_package"]},
            {"id": "pkgflowb3", "from": "pkg3", "to": "modb3", "kind": "generic",
             "carries": ["update_package"]},
            {"id": "collude3", "from": "moda3", "to": "modb3", "kind": "intra_segment",
             "carries": ["bus_frame"]},
            {"id": "arbitrate3", "from": "busctl3", "to": "pay3", "kind": "intra_segment",
             "carries": ["command"]},
        ],
    }
    bridge_settings = {
        "entry_points": ["pkg3"], "initial_modes": {"sat3": "pre_launch"},
        "attacker": {"initial_control": [
            {"id": "em3", "type": "em_receiver"},
            {"id": "tx3", "type": "rf_transmitter"},
            {"id": "rx3", "type": "rf_receiver"},
        ]},
    }
    bridge_calc = {
        "attacker_links": [
            {"resource": "tx3", "flow": "up3", "capability": "rf_frame",
             "evidence": {"fixture": "verified"}},
            {"resource": "rx3", "flow": "down3", "capability": "rf_frame",
             "evidence": {"fixture": "verified"}},
        ],
        "physical": [{"resource": "em3", "target": "auth3",
                      "kind": "em_observation", "evidence": {"fixture": "verified"}}],
    }
    bridge_facts = generate_static(bridge_system, bridge_settings, bridge_calc)
    for pred, args in [
        ("authProcessorFor", ("auth3", "up3")),
        ("records", ("rec3", "up3", "accepted_command_pdu")),
        ("stores", ("rec3", "accepted_command_pdu", "sat3")),
        ("carries", ("down3", "accepted_command_pdu")),
        ("flowProtection", ("up3", "source_auth", "used")),
        ("func", ("busctl3", "bus_arbitration")),
        ("flow", ("pkgflowa3", "pkg3", "moda3")),
        ("role", ("modb3", "software_module")),
        ("link", ("tx3", "com3", "up3", "rf_frame")),
        ("link", ("com3", "rx3", "down3", "rf_frame")),
        ("physicalOpportunity", ("em3", "auth3", "em_observation")),
    ]:
        assert bridge_facts.has(pred, *args), (pred, args)
    print("static producer fixtures passed: PNT, laser, propulsion safing, key scope, command echo, module delivery, bus arbitration")


if __name__ == "__main__":
    main()
