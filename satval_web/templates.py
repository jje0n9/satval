"""Executable teaching examples with explicit hypothetical design assumptions."""
from copy import deepcopy
from pathlib import Path
from uuid import uuid4

from satval_project import Project, load_project
from .dfd import add_component, synchronize


def analysis_example_layout(p, name):
    """Readable placement only; all original facts/physical settings remain intact."""
    from .dfd import prepare
    prepare(p)
    if name == "e01":
        regions = {"red_team": (30, 440, 420, 390), "mission_gs": (30, 20, 420, 300), "sat_main": (760, 260, 420, 390)}
        positions = {"red_team_sdr_tx": (95, 515), "red_team_sdr_rx": (265, 660), "ttc_rf_frontend_module": (895, 390)}
    else:
        regions = {"red_team": (30, 160, 340, 470), "sat_relay": (670, 160, 570, 470), "sat_target": (1560, 160, 340, 470)}
        positions = {"red_team_sdr_tx": (85, 245), "red_team_sdr_rx": (185, 440), "relay_rf_frontend": (730, 325),
                     "relay_isl_router": (1020, 325), "target_payload_gateway": (1650, 325)}
    for asset, (x, y, width, height) in regions.items():
        p.diagram["nodes"][asset].update(x=x, y=y, width=width, height=height)
    for asset, (x, y) in positions.items():
        p.diagram["nodes"][asset].update(x=x, y=y)
    return p


def space_example():
    source = load_project(Path(__file__).resolve().parents[1] / "tests/fixtures/legacy/projects/e01.satval.json")
    p = Project("Space-system DFD example", scenario=deepcopy(source.scenario))
    p.diagram["layout_version"] = 2
    for predicate, asset in (("attacker", "red_team"), ("groundStation", "mission_gs"), ("satellite", "sat_main")):
        p.add_fact(f"{predicate}({asset}).")
    p.diagram["nodes"] = {
        "red_team": {"label": "External attacker", "container": True, "x": -335, "y": 360, "width": 500, "height": 375},
        "operator": {"model_node": True, "kind": "external_entity", "dfd_type": "external_entity", "label": "Operator console", "x": 0, "y": 100},
        "mission_gs": {"label": "Mission ground station", "container": True, "trust_boundary": True, "x": 215, "y": 45, "width": 335, "height": 690},
        "sat_main": {"label": "Satellite A", "container": True, "trust_boundary": True, "x": 650, "y": 45, "width": 665, "height": 690},
    }
    for asset, template, parent, x, y in [
        ("ground_command", "ground_command", "mission_gs", 310, 135),
        ("ground_radio", "ground_transceiver", "mission_gs", 310, 345),
        ("mission_data", "mission_database", "mission_gs", 300, 575),
        ("ttc", "radio", "sat_main", 690, 345),
        ("obc", "cdh", "sat_main", 900, 345),
        ("flight_sw", "flight_software", "sat_main", 1120, 160),
        ("boot", "bootloader", "sat_main", 1120, 355),
        ("storage", "mass_memory", "sat_main", 1115, 575),
        ("payload", "payload", "sat_main", 900, 565),
        ("adcs", "adcs", "sat_main", 690, 565),
        ("eps", "eps", "sat_main", 900, 140),
    ]:
        add_component(p, asset, template, None, parent)
        p.diagram["nodes"][asset].update(x=x, y=y)
    # Attacker-owned terminals are explicit, as required by canUseRF* rules.
    for asset, capability, x, y, label in [
        ("red_team_sdr_tx", "hasRFTransmitter", -285, 430, "Attacker SDR transmitter"),
        ("red_team_sdr_rx", "hasRFReceiver", -65, 560, "Attacker SDR receiver"),
    ]:
        p.add_fact(f"componentOf({asset}, red_team).")
        p.add_fact(f"{capability}({asset}).")
        p.diagram["nodes"][asset] = {"label": label, "dfd_type": "process", "x": x, "y": y}
    p.diagram["boundaries"] = [{"id": "flight_domain", "label": "Flight-software execution area", "x": 1085, "y": 105,
                                  "width": 225, "height": 415, "members": []}]
    assumptions = []
    for source, target, label, medium, protocol, port, reason in [
        ("operator", "ground_command", "Operational command", "network_access", "tcp", 443,
         "Assumes the operator browser console accesses the ground command API over HTTPS (TCP 443). This does not assign a network port to the person."),
        ("ground_command", "ground_radio", "Command frame", "network_access", "tcp", 5001,
         "Assumes the ground command server accesses the separate transceiver's frame-forwarding service on TCP 5001. This port is for the example only."),
        ("ground_radio", "mission_data", "Telemetry Record", "network_access", "tcp", 5432,
         "Assumes the receiver writes telemetry to the mission PostgreSQL database on TCP 5432. This is separate from SatVAL's own storage."),
        ("ground_radio", "ttc", "Command uplink", "rf", "", 0,
         "RF flow from the ground transmitter to the satellite TT&C receiver. Actual availability is calculated from endpoint properties, orbit, time, and RF conditions."),
        ("ttc", "ground_radio", "Telemetry Downlink", "rf", "", 0,
         "RF flow from the satellite TT&C transmitter to the ground receiver. The reverse direction is calculated separately from the uplink."),
        ("ttc", "obc", "Received command", "internal_bus", "can", 0,
         "Assumes a directed CAN interface carrying commands from the TT&C front end to the OBC. This connection alone does not grant permission to change values."),
        ("obc", "flight_sw", "Control request", "data_flow", "", 0,
         "A logical call between the OBC and software running on it. It remains a data flow without claiming a physical bus between devices."),
        ("boot", "flight_sw", "Executable image", "data_flow", "", 0,
         "A logical flow in which the boot loader passes and starts the flight-software image. It does not imply network access or arbitrary code execution."),
        ("storage", "boot", "Boot image", "internal_bus", "spi", 0,
         "Assumes the boot loader reads an image from SPI storage. The line shows data direction, not write permission to storage."),
        ("payload", "storage", "Mission data", "internal_bus", "spacewire", 0,
         "Assumes the payload sends large mission data through a SpaceWire storage interface."),
        ("adcs", "obc", "Attitude status", "internal_bus", "can", 0,
         "Assumes a CAN interface sends status from the ADCS device to the OBC. It does not add reverse-direction control permission."),
        ("eps", "obc", "Power status", "internal_bus", "can", 0,
         "Assumes a CAN interface sends power status to the OBC. It does not add permission to manipulate power."),
    ]:
        if medium in {"network_access", "internal_bus"}:
            sid = p.add_flow(source, target, medium, protocol=protocol, port=port)
            p.diagram.setdefault("flow_metadata", {})[sid] = {"label": label}
        else:
            p.diagram.setdefault("flows", []).append({"id": "f_" + uuid4().hex, "source": source, "target": target,
                "kind": medium, "label": label, "arguments": [], "origin": "design"})
        assumptions.append(dict(source=source, target=target, label=label, reason=reason))
    # No attack conclusions or pre-compromised nodes are asserted. The engine
    # must derive the foothold, interface permission and final effect.
    for fact in [
        "networkServiceInfo(ground_command, mission_api, tcp, 443, operator_role).",
        "networkServiceInfo(ground_radio, frame_ingest, tcp, 5001, radio_role).",
        "networkServiceInfo(mission_data, telemetry_db, tcp, 5432, telemetry_writer).",
        "osintAvailable(sat_main).",
        "reconSourceAvailable(sat_main, open_source, rf_link).",
        "reconSourceAvailable(sat_main, open_source, command).",
        "providesTelemetry(ttc).",
        "spaceProtocolInfo(ttc, uplink, ttc_tc_main, ccsds_tc, plain).",
        "spaceProtocolInfo(ttc, downlink, ttc_tm_main, ccsds_tm, plain).",
        "networkServiceInfo(ttc, ttc_tc_main, rf, 0, radio_fw).",
        "protocolAuthService(ttc, uplink, ccsds_tc, disabled).",
        "protocolConfService(ttc, downlink, ccsds_tm, disabled).",
        "vulExists(ttc, example_tc_parser_rce, ttc_tc_main, remoteExploit, execCode).",
        "busOriginValidationWeak(obc).",
        "interfacePermission(ttc, obc, modify_values).",
    ]:
        p.add_fact(fact)
    p.set_entry("red_team")
    p.set_target("obc", goals=["modifyOnBoardValues(red_team, obc)"])
    p.extensions["example_note"] = "An executable teaching example with explicit hypothetical communications and security assumptions. It makes no claim about a real satellite's design or vulnerabilities. Orbit and RF values are reused from example e01."
    p.extensions["connection_assumptions"] = assumptions
    p.extensions["security_assumptions"] = [
        "Assumes the attacker operates an SDR transmitter and receiver and that satellite RF and command information is publicly available.",
        "Assumes TT&C command authentication and downlink confidentiality are disabled and the RF command parser has a hypothetical remote-code-execution flaw (example_tc_parser_rce). This is not a real CVE.",
        "Assumes weak source validation on the OBC internal bus and explicitly permits modify_values on the TT&C-to-OBC interface. An ordinary line alone does not imply this permission.",
        "The goal is modification of OBC values. Two logical software flows are not converted into communication-access facts, and the example is not an exhaustive analysis of every component threat.",
    ]
    synchronize(p)
    return p
