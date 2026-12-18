"""Build the reviewed SPARTA v2 clauses and a rule-by-rule evidence catalog.

Only clauses listed below are emitted. An unreviewed graph edge never becomes
an executable rule merely because it appears in a prior schematic workbook.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = json.loads((ROOT / "workspace_data/sparta_audit_2026-11-05/official-index.json").read_text(encoding="utf-8"))
RULES: list[dict] = []
_NEXT_RULE_ID = 1


def format_body(body: str) -> str:
    """Break between body atoms while keeping each predicate's arguments together."""
    parts: list[str] = []
    depth = 0
    start = 0
    for index, char in enumerate(body):
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
        elif char == "," and depth == 0:
            parts.append(body[start:index].strip())
            start = index + 1
    parts.append(body[start:].strip())
    return ",\n    ".join(parts)


def add(tech: str, label: str, head: str, body: str, quote: str,
        confidence: str, reason: str, mapping: str, evidence_tech: str | None = None) -> None:
    global _NEXT_RULE_ID
    source_tech = evidence_tech or tech
    if source_tech != "HELPER":
        description = INDEX[source_tech]["description"]
        if quote not in description:
            raise ValueError(f"Quote missing from SPARTA {source_tech}: {quote}")
    if confidence not in {"H", "M", "L"}:
        raise ValueError(confidence)
    if not re.fullmatch(r"[A-Za-z0-9 ]+", label):
        raise ValueError(label)
    rule_label = label if tech == "HELPER" else f"{tech.replace('-', ' ').replace('.', ' ')} {label}"
    if not re.fullmatch(r"[A-Za-z0-9 ]+", rule_label):
        raise ValueError(rule_label)
    rule_id = f"V2-{_NEXT_RULE_ID:04d}"
    _NEXT_RULE_ID += 1
    RULES.append(dict(id=rule_id, tech=tech, label=rule_label,
                      head=head, body=body, quote=quote,
                      confidence=confidence, reason=reason, mapping=mapping,
                      url=INDEX[source_tech]["url"] if source_tech != "HELPER" else
                      "https://github.com/risksense/mulval/blob/master/kb/interaction_rules.P"))


# Shared states. A network route and a credential have separate meanings.
add("HELPER", "Initial Resource Control", "attackerControls(Resource, Type)",
    "initialControl(Resource, Type)", "", "H",
    "The selected attacker assumption names both the resource and its type.", "Attacker assumptions")
add("HELPER", "Reach Ground Service", "groundRoute(Entry, Service)",
    "entryPoint(Entry), groundPath(Entry,Service,Route)", "", "H",
    "A computed ground route supports reachability only, not a login or compromise.", "Entry and computed ground route")
add("HELPER", "Read Ground Store", "groundReadAccess(Store, Sat)",
    "groundRoute(Entry, Store), attackerControls(Cred, credential), credentialScope(Cred, Store, read), stores(Store, Kind, Sat)",
    "", "M", "Requires an explicitly held read credential for this same store and satellite.",
    "Entry, ground route, credential scope, store")
add("HELPER", "Command Ground Service", "groundCommandAccess(Commander, Sat)",
    "groundRoute(Entry, Commander), attackerControls(Cred, credential), credentialScope(Cred, Commander, command), componentOf(Commander, Station), groundRole(Station, Sat, Role)",
    "", "M", "The account must have command scope on the reachable service for this mission.",
    "Entry, ground route, command credential, mission ground station")

# Acquisition branches remain separate from initially controlled assets.
add("RD-0001.01", "Acquire RF Receiver", "attackerControls(Resource, rf_receiver)",
    "procurementOption(Resource, Provider, rf_receiver)",
    "adversaries may acquire or assemble their own RF ground stack", "M",
    "A scenario procurement option models a feasible acquisition, not an initial possession.",
    "Attacker procurement option")
add("RD-0001.01", "Acquire RF Transmitter", "attackerControls(Resource, rf_transmitter)",
    "procurementOption(Resource, Provider, rf_transmitter)",
    "adversaries may acquire or assemble their own RF ground stack", "M",
    "Transmitting equipment is a separate OR branch from receiving equipment.",
    "Attacker procurement option")
add("RD-0001.02", "Acquire Ground Service Right", "attackerControls(Resource, service_right)",
    "procurementOption(Resource, Provider, service_right), serviceRightScope(Resource, Provider, Use)",
    "adversaries may rent time on commercial ground networks", "M",
    "The purchased right is limited by provider and use; it is not provider compromise.",
    "Attacker service right and provider")
add("RD-0005.04", "Acquire Jammer", "attackerControls(Resource, jammer)",
    "procurementOption(Resource, Provider, jammer)",
    "Actors may obtain portable or fixed jammers", "M",
    "Acquisition is an alternative to initial jammer control.", "Attacker procurement option")

# Reconnaissance: a source's existence is not a data copy.
add("REC-0001", "Gather Public Design Information", "designKnowledge(Sat)",
    "publiclyAvailable(Sat, design_config)",
    "Adversaries combine open sources", "M",
    "An available public design source can be gathered for this satellite.",
    "Public design material about a satellite")
add("REC-0001", "Gather Private Design Information", "designKnowledge(Sat)",
    "attackerDataCopy(Sat, design_config, Store)",
    "with gray sources", "M",
    "Private information requires a prior attacker copy rather than mere storage.",
    "Ground store or partner store and acquired copy")
add("REC-0005.01", "Capture Uplink Frames", "observedUplink(Sat, Flow)",
    "infrastructureReady(Receiver, rf_receiver), flow(Flow, GroundTx, SatComms), flowKind(Flow, uplink), carries(Flow, command), componentOf(SatComms, Sat), link(GroundTx, Receiver, Flow, rf_frame)",
    "capturing the command path from ground to spacecraft", "M",
    "The RF receiver must be controlled and have a computed view of this same uplink.",
    "RF receiver, uplink flow, spacecraft communications")
add("REC-0005.02", "Capture Downlink Frames", "observedDownlink(Sat, Flow)",
    "infrastructureReady(Receiver, rf_receiver), flow(Flow, SatComms, GroundRx), flowKind(Flow, downlink), componentOf(SatComms, Sat), link(SatComms, Receiver, Flow, rf_frame)",
    "Downlink collection aims to harvest housekeeping telemetry", "M",
    "The captured downlink is tied to its originating satellite and computed RF view.",
    "RF receiver, downlink flow, spacecraft communications")

# Access and exfiltration. These clauses deliberately retain store and satellite IDs.
add("IA-0007", "Ground Read Foothold", "groundFoothold(Service, Sat)",
    "groundReadAccess(Service, Sat), componentOf(Service, Station), groundRole(Station, Sat, Role)",
    "Once inside, a threat actor can prepare on-orbit updates", "M",
    "A maliciously held scoped credential provides a limited ground foothold; it does not grant command rights.",
    "Ground store, station, satellite, read credential")
add("IA-0007", "Ground Command Foothold", "groundFoothold(Service, Sat)",
    "groundCommandAccess(Service, Sat)",
    "craft and queue valid telecommands", "M",
    "The command-scoped branch is separate from read access.",
    "Ground command service, station, satellite, command credential")
add("IA-0007.02", "Command Via Mission Ground", "missionCommandSubmission(Sat, Uplink)",
    "groundCommandAccess(GroundTx, Sat), componentOf(GroundTx, Station), groundRole(Station, Sat, Role), flow(Uplink, GroundTx, SatComms), flowKind(Uplink, uplink), carries(Uplink, command), componentOf(SatComms, Sat), link(GroundTx, SatComms, Uplink, rf_frame)",
    "use a compromised, mission-owned ground system to transmit legitimate-looking commands", "M",
    "Command scope on the transmitter itself and mission RF contact allow submission, not automatic spacecraft acceptance.",
    "Ground command service, ground transmitter, uplink, satellite communications")
add("IA-0007.02", "Route Command Via Mission Ground", "missionCommandSubmission(Sat, Uplink)",
    "groundCommandAccess(Commander, Sat), groundPath(Commander,GroundTx,Route), carries(Route, command), componentOf(GroundTx, Station), groundRole(Station, Sat, Role), flow(Uplink, GroundTx, SatComms), flowKind(Uplink, uplink), carries(Uplink, command), componentOf(SatComms, Sat), link(GroundTx, SatComms, Uplink, rf_frame)",
    "inserting commands or procedures into existing timelines", "M",
    "A separate ground command process must have a computed command-carrying route to the transmitter.",
    "Ground command service, routed command data, ground transmitter, uplink")
add("EXF-0007", "Copy Ground Archive", "attackerDataCopy(Sat, Kind, Store)",
    "groundFoothold(Store, Sat), groundReadAccess(Store, Sat), stores(Store, Kind, Sat)",
    "harvest procedure logs and command histories", "M",
    "The read foothold and stored artifact refer to the same store and satellite.",
    "Ground archive or database, stored data kind")

# Previously accepted command content is more specific than command history.
# The accepted_data_export_command value must be selectable in store data kinds.
add("HELPER", "Recognize Accepted Export Command", "acceptedExportCommand(Sat, Uplink)",
    "attackerDataCopy(Sat, accepted_data_export_command, Store), records(Store, Uplink, accepted_data_export_command), flowKind(Uplink, uplink)",
    "previously accepted by the spacecraft", "M",
    "The stored item must be a complete previously accepted export command, not just a log title.",
    "Command archive data kind and producing uplink", evidence_tech="EX-0001.01")
add("EX-0001.01", "Submit Accepted Export Command", "replaySubmitted(Sat, Uplink)",
    "acceptedExportCommand(Sat, Uplink), attackerControls(Transmitter, rf_transmitter), flow(Uplink, GroundTx, SatComms), componentOf(SatComms, Sat), link(Transmitter, SatComms, Uplink, rf_frame)",
    "Threat actors may resend authentic-looking telecommands", "M",
    "RF submission is separated from command acceptance and subsequent effects.",
    "Attacker transmitter, uplink, spacecraft communications")
add("EX-0001.01", "Submit Recorded Export Command", "replayExportSubmitted(Sat, Uplink)",
    "acceptedExportCommand(Sat, Uplink), attackerControls(Transmitter, rf_transmitter), flow(Uplink, GroundTx, SatComms), componentOf(SatComms, Sat), link(Transmitter, SatComms, Uplink, rf_frame)",
    "Threat actors may resend authentic-looking telecommands", "M",
    "The submitted PDU is the specifically recorded data export command on this uplink.",
    "Recorded export command, attacker transmitter, same uplink")
add("EXF-0001", "Replay Export Downlink", "replayExportCaptured(Sat, Downlink)",
    "replayExportSubmitted(Sat, Uplink), observedDownlink(Sat, Downlink), flow(Downlink, SatComms, GroundRx), componentOf(SatComms, Sat), carries(Downlink, payload_science), componentOf(ExportUnit, Sat), func(ExportUnit, data_export), dataPath(ExportUnit, SatComms, payload_science)",
    "re-sends previously valid commands or procedures to cause the spacecraft to transmit data again, then captures the resulting downlink", "M",
    "The same previously accepted export command is replayed, and the native export function feeds the capturable downlink through a drawn data path. This is a possible attack outcome, not a measured flight event.",
    "Accepted export command record, uplink, export function, downlink receiver")
add("IMP-0007", "Native Export Function Abuse", "impact(Sat, 'IMP-0007')",
    "replayExportCaptured(Sat, Downlink)",
    "deliberate use or triggering of functionality that already exists", "M",
    "The predicted replay uses an existing data-export function for unauthorized collection.",
    "Spacecraft data export function and same satellite downlink")

# Jamming and load are modeled as separate effects. They are not a generic
# implication from RF contact alone; the resource must be a controlled jammer.
add("EX-0016.01", "Jam Spacecraft Uplink", "uplinkJammed(Sat, Uplink)",
    "counterspaceCapability(Jammer, jammer), flow(Uplink, GroundTx, SatComms), flowKind(Uplink, uplink), componentOf(SatComms, Sat), link(Jammer, SatComms, Uplink, rf_signal)",
    "Uplink jamming prevents acceptance of telecommands", "M",
    "The computed jammer-to-receiver signal opportunity is scoped to this uplink.",
    "Attacker jammer, uplink flow, spacecraft receiver")
add("EX-0016.02", "Jam Ground Downlink", "downlinkJammed(Sat, Downlink)",
    "counterspaceCapability(Jammer, jammer), flow(Downlink, SatComms, GroundRx), flowKind(Downlink, downlink), componentOf(SatComms, Sat), link(Jammer, GroundRx, Downlink, rf_signal)",
    "creating noise in the same frequency as the downlink signal", "M",
    "The same downlink and receiving terminal are required; a jammer near the spacecraft is not enough.",
    "Attacker jammer, downlink flow, ground receiving terminal")
add("EX-0013.02", "Flood Receiver With RF Noise", "invalidInputLoad(Sat, SatComms)",
    "uplinkJammed(Sat, Uplink), flow(Uplink, GroundTx, SatComms)",
    "noise, malformed frames, or near-valid messages", "M",
    "Continuous jammer noise is one RF-layer erroneous-input branch, not all flooding methods.",
    "Uplink flow and spacecraft receiver")
add("EX-0013", "Flood Spacecraft Receiver", "flooding(Sat, SatComms)",
    "invalidInputLoad(Sat, SatComms)",
    "continuous carriers, wideband noise, or protocol-shaped bursts", "M",
    "The child RF-noise variant is classified under flooding.",
    "Spacecraft communications receiver")
add("IMP-0011", "Uplink Flow Disruption", "impact(Sat, 'IMP-0011')",
    "uplinkJammed(Sat, Uplink)",
    "prevent traffic from arriving", "M",
    "Interference can prevent mission command traffic on the same uplink.",
    "Spacecraft uplink")
add("IMP-0011", "Downlink Flow Disruption", "impact(Sat, 'IMP-0011')",
    "downlinkJammed(Sat, Downlink)",
    "prevent traffic from arriving", "M",
    "Interference can prevent downlink delivery to the receiving terminal.",
    "Spacecraft downlink and ground receiver")
add("IMP-0013", "Receiver Resource Contention", "impact(Sat, 'IMP-0013')",
    "flooding(Sat, SatComms), asset(Sat, satellite), componentOf(SatComms, Sat), role(SatComms, com)",
    "deliberate depletion or monopolization of a finite spacecraft resource", "M",
    "Only the spacecraft-side receiver flooding branch supports this impact on the satellite.",
    "Spacecraft communications receiver")
add("EX-0013", "Flood Induced Safe Transition", "safeModeInduced(Sat)",
    "flooding(Sat, SatComms), asset(Sat, satellite), initialMode(Sat, operational), componentOf(Fdir, Sat), func(Fdir, watchdog_fdir)",
    "autonomy entering protective modes due to backlogged health data", "M",
    "A modeled FDIR function and operational starting mode make protective transition a possible effect; the graph does not assert that it happened in a real flight.",
    "Spacecraft communications receiver and FDIR process")
add("IMP-0008", "Flood Induced Mode Change", "impact(Sat, 'IMP-0008')",
    "safeModeInduced(Sat)",
    "deliberate alteration of a spacecraft’s operational state", "M",
    "The derived protective-mode transition changes the satellite state.",
    "Satellite mode and FDIR process")


# REC sub-techniques preserve the facet as an argument of one reusable
# knowledge predicate. A private artifact must first be copied by a TECH;
# storage alone is never an attacker precondition. Kind is the selectable
# storage/public-source category, not a product/version claim.
def _excerpt(tech: str, words: int = 10) -> str:
    description = INDEX[tech]["description"]
    matches = list(re.finditer(r"\S+", description))
    return description[:matches[min(words, len(matches))-1].end()]


REC_FACETS = {
    "REC-0001.01": ("software_design", "software_design", "REC-0001"),
    "REC-0001.02": ("firmware_design", "firmware_design", "REC-0001"),
    "REC-0001.03": ("cryptographic_design", "cryptographic_design", "REC-0001"),
    "REC-0001.04": ("data_bus_design", "data_bus_design", "REC-0001"),
    "REC-0001.05": ("thermal_design", "thermal_design", "REC-0001"),
    "REC-0001.06": ("maneuver_control_design", "maneuver_control_design", "REC-0001"),
    "REC-0001.07": ("payload_design", "payload_design", "REC-0001"),
    "REC-0001.08": ("power_design", "power_design", "REC-0001"),
    "REC-0001.09": ("fault_management_design", "fault_management_design", "REC-0001"),
    "REC-0002.01": ("spacecraft_identifiers", "spacecraft_identifiers", "REC-0002"),
    "REC-0002.02": ("mission_organization", "mission_organization", "REC-0002"),
    "REC-0002.03": ("mission_operations", "mission_operations", "REC-0002"),
    "REC-0003.01": ("communications_equipment", "communications_equipment", "REC-0003"),
    "REC-0003.02": ("commanding_details", "commanding_details", "REC-0003"),
    "REC-0003.03": ("mission_channels", "mission_channels", "REC-0003"),
    "REC-0003.04": ("valid_credentials", "valid_credentials", "REC-0003"),
    "REC-0004.01": ("flight_termination_design", "flight_termination_design", "REC-0004"),
    "REC-0006.01": ("fsw_development_environment", "fsw_development_environment", "REC-0006"),
    "REC-0006.02": ("fsw_security_testing", "fsw_security_testing", "REC-0006"),
    "REC-0008.01": ("hardware_supply_chain", "hardware_supply_chain", "REC-0008"),
    "REC-0008.02": ("software_supply_chain", "software_supply_chain", "REC-0008"),
    "REC-0008.03": ("known_weaknesses", "known_weaknesses", "REC-0008"),
    "REC-0008.04": ("business_relationships", "business_relationships", "REC-0008"),
}

_parent_result = {
    "REC-0001": "designKnowledge(Sat)",
    "REC-0002": "knowledge(Sat, spacecraft_descriptors)",
    "REC-0003": "knowledge(Sat, communications_posture)",
    "REC-0004": "knowledge(Sat, launch_information)",
    "REC-0006": "knowledge(Sat, fsw_development)",
    "REC-0008": "knowledge(Sat, supply_chain)",
}

for _tech, (_data_kind, _facet, _parent) in REC_FACETS.items():
    _name = INDEX[_tech]["name"]
    _label = "Gather " + re.sub(r"[^A-Za-z0-9 ]", " ", _name)
    add(_tech, _label + " Private Source", f"knowledge(Sat, {_facet})",
        f"attackerDataCopy(Sat, {_data_kind}, Store)", _excerpt(_tech), "M",
        "The attacker first obtains a copy of the same satellite's facet-specific material; its mere existence is insufficient.",
        f"Store category {_data_kind} and satellite subject")
    _description = INDEX[_tech]["description"].lower()
    if any(term in _description for term in ("public", "open-source", "open source", "papers", "filings")):
        add(_tech, _label + " Public Source", f"knowledge(Sat, {_facet})",
            f"publiclyAvailable(Sat, {_data_kind})", _excerpt(_tech), "M",
            "The selected public source is tied to this satellite and this information facet.",
            f"Public source category {_data_kind} and satellite subject")
    add(_parent, "Combine " + re.sub(r"[^A-Za-z0-9 ]", " ", INDEX[_parent]["name"]),
        _parent_result[_parent], f"knowledge(Sat, {_facet})", _excerpt(_parent), "M",
        "The narrower reconnaissance result satisfies a broader parent category for the same satellite.",
        f"Satellite reconnaissance facet {_facet}")

add("REC-0003.04", "Gather Command Authentication Key", "reconCommandKey(Sat)",
    "attackerDataCopy(Sat, credential_key, Store)",
    "Targets include TT&C authentication keys and counters", "M",
    "The acquired credential is specifically a command authentication key. This is the same copied material that RD-0003.02 could describe, so the two techniques are not counted as sequential acquisitions.",
    "Copied command key in a mission-linked store")
add("HELPER", "Classify Reconnaissance Command Key", "attackerKeyMaterial(Sat)",
    "reconCommandKey(Sat)", "", "M",
    "A copied command key is cryptographic material, without requiring another acquisition technique.",
    "REC-0003.04 command key copy")

# Parent techniques with no reviewed child artifact route still require a
# concrete selected source. They are distinct from eavesdropping and scanning.
for _tech, _kind, _facet in [
    ("REC-0002", "spacecraft_descriptors", "spacecraft_descriptors"),
    ("REC-0003", "communications_design", "communications_posture"),
    ("REC-0004", "launch_information", "launch_information"),
    ("REC-0006", "fsw_development", "fsw_development"),
    ("REC-0008", "supply_chain", "supply_chain"),
    ("REC-0009", "mission_overview", "mission_information"),
]:
    add(_tech, "Gather " + re.sub(r"[^A-Za-z0-9 ]", " ", INDEX[_tech]["name"])
        + " Public Source", f"knowledge(Sat, {_facet})",
        f"publiclyAvailable(Sat, {_kind})", _excerpt(_tech), "M",
        "A public source about this satellite can be collected into the stated knowledge category.",
        f"Public source category {_kind} and satellite subject")
    add(_tech, "Gather " + re.sub(r"[^A-Za-z0-9 ]", " ", INDEX[_tech]["name"])
        + " Private Source", f"knowledge(Sat, {_facet})",
        f"attackerDataCopy(Sat, {_kind}, Store)", _excerpt(_tech), "M",
        "A nonpublic source must be copied before it becomes attacker knowledge.",
        f"Store category {_kind} and satellite subject")

add("REC-0005", "Inspect Uplink Traffic", "knowledge(Sat, mission_traffic)",
    "observedUplink(Sat, Flow)", _excerpt("REC-0005"), "M",
    "Previously captured uplink frames satisfy one passive collection branch.",
    "Uplink and RF receiver")
add("REC-0005", "Inspect Downlink Traffic", "knowledge(Sat, mission_traffic)",
    "observedDownlink(Sat, Flow)", _excerpt("REC-0005"), "M",
    "Previously captured downlink frames satisfy a separate passive collection branch.",
    "Downlink and RF receiver")
add("REC-0007", "Observe Safe Mode Indicators", "knowledge(Sat, safe_mode_indicators)",
    "initialMode(Sat, safe), observedDownlink(Sat, Flow), carries(Flow, status_event)",
    _excerpt("REC-0007"), "M",
    "A Safe starting mode and receivable status or event flow support an indicator observation scenario.",
    "Satellite mode, status downlink, RF receiver")

add("REC-0005.04", "Probe RF Response", "knowledge(Sat, active_rf_response)",
    "attackerControls(Transmitter, rf_transmitter), flow(Uplink, GroundTx, SatComms), flowKind(Uplink, uplink), componentOf(SatComms, Sat), link(Transmitter, SatComms, Uplink, rf_frame), observedDownlink(Sat, Downlink)",
    _excerpt("REC-0005.04"), "M",
    "An attacker transmitter can send a probe while a separately modeled receiver can observe the same satellite's response; response causation is scenario possible.",
    "Attacker transmitter, uplink, downlink receiver")
add("REC-0005.03", "Observe Proximity Emissions", "knowledge(Sat, proximity_emissions)",
    "attackerControls(Platform, satellite), physicalOpportunity(Platform, Sat, proximity), componentOf(Instrument, Platform), attackerControls(Instrument, em_receiver), componentOf(TargetUnit, Sat), hasInterface(TargetUnit, em_exposure)",
    _excerpt("REC-0005.03"), "M",
    "The attacker controls a nearby platform and mounted EM receiver with an exposed spacecraft target.",
    "Attacker satellite, mounted receiver, physical opportunity, target interface")


# RD capabilities are produced by procurement or prior access. A mere
# procurement option is the start of an acquisition TECH, not initial control.
for _tech, _type, _label in [
    ("RD-0001.03", "satellite", "Acquire Spacecraft"),
    ("RD-0005.02", "laser_hpm", "Acquire Directed Energy Asset"),
    ("RD-0005.03", "kinetic_asset", "Acquire Kinetic Asset"),
    ("RD-0003.01", "exploit_tool", "Acquire Exploit Tool"),
]:
    add(_tech, _label, f"attackerControls(Resource, {_type})",
        f"procurementOption(Resource, Provider, {_type})", _excerpt(_tech), "M",
        "The explicitly selected acquisition option can yield attacker control of the same resource.",
        f"Attacker procurement option with type {_type}")

add("RD-0001.04", "Acquire Launch Service", "attackerControls(Right, service_right)",
    "procurementOption(Right, Provider, service_right), serviceRightScope(Right, Provider, launch)",
    _excerpt("RD-0001.04"), "M",
    "The selected service right and launch scope model service acquisition, not ownership of a launch facility.",
    "Attacker launch service right and provider")
add("RD-0005.01", "Use Acquired Launch Service", "launchServiceAvailable(Provider)",
    "attackerControls(Right, service_right), serviceRightScope(Right, Provider, launch)",
    _excerpt("RD-0005.01"), "M",
    "A launch service is acquired through an explicit right scoped to launch.",
    "Attacker launch service right and provider")

for _type in ("rf_receiver", "rf_transmitter", "satellite", "service_right"):
    add("RD-0001", "Prepare Attack Infrastructure", f"infrastructureReady(Resource, {_type})",
        f"attackerControls(Resource, {_type})", _excerpt("RD-0001"), "M",
        "The resource is controlled after an initial assumption or acquisition branch; type remains explicit.",
        f"Attacker resource type {_type}")
for _type in ("jammer", "laser_hpm", "kinetic_asset"):
    add("RD-0005", "Prepare Counterspace Capability", f"counterspaceCapability(Resource, {_type})",
        f"attackerControls(Resource, {_type})", _excerpt("RD-0005"), "M",
        "A controlled resource of this specific type provides one noncyber capability branch.",
        f"Attacker resource type {_type}")

add("RD-0003.02", "Obtain Ground Cryptographic Material", "attackerKeyMaterial(Sat)",
    "attackerDataCopy(Sat, credential_key, Store)", _excerpt("RD-0003.02"), "M",
    "Copying key material is distinct from knowing whether it authorizes a particular service.",
    "Ground store containing credential or key material")
add("RD-0003", "Prepare Exploit Capability", "cyberCapability(Resource, exploit_tool)",
    "attackerControls(Resource, exploit_tool)", _excerpt("RD-0003"), "M",
    "An acquired or initially held exploit tool provides a cyber capability; applicability to a target is separate.",
    "Attacker exploit tool")
add("RD-0003", "Prepare Key Capability", "keyCapability(Sat)",
    "attackerKeyMaterial(Sat)", _excerpt("RD-0003"), "M",
    "Acquired key material is a capability without automatic command authority.",
    "Attacker held key material about a satellite")

add("HELPER", "Write Ground Service", "groundWriteAccess(Service, Sat)",
    "groundRoute(Entry, Service), attackerControls(Cred, credential), credentialScope(Cred, Service, write), componentOf(Service, Station), groundRole(Station, Sat, Role)",
    "", "M", "The credential is explicitly scoped to write at this reachable service and mission.",
    "Entry, computed ground route, write credential, mission service")
add("RD-0004.01", "Select RF Delivery Path", "selectedDelivery(Sat, uplink)",
    "attackerControls(Transmitter, rf_transmitter), flow(Uplink, GroundTx, SatComms), flowKind(Uplink, uplink), componentOf(SatComms, Sat), link(Transmitter, SatComms, Uplink, rf_frame)",
    _excerpt("RD-0004.01"), "M",
    "A controlled transmitter and compatible computed uplink provide a concrete delivery choice.",
    "Attacker transmitter, mission uplink, spacecraft communications")
add("RD-0004.02", "Stage Payload On Ground", "payloadStaged(Sat, Service)",
    "groundWriteAccess(Service, Sat), attackerControls(Payload, exploit_tool)",
    _excerpt("RD-0004.02"), "M",
    "A writable reachable service and controlled payload tool allow prepositioning on the mission ground segment.",
    "Ground write service, attacker exploit payload")
add("RD-0004", "Prepare Staged Operation", "stagedOperation(Sat)",
    "payloadStaged(Sat, Service)", _excerpt("RD-0004"), "M",
    "The payload staging result satisfies a narrower preparation branch.",
    "Mission ground staging service")
add("RD-0004", "Prepare RF Operation", "stagedOperation(Sat)",
    "selectedDelivery(Sat, uplink)", _excerpt("RD-0004"), "M",
    "A selected RF delivery path provides an alternative preparation branch.",
    "Attacker transmitter and mission uplink")

add("RD-0002.01", "Compromise Mission Ground Infrastructure", "compromisedInfrastructure(Station)",
    "groundFoothold(Service, Sat), componentOf(Service, Station), groundRole(Station, Sat, Role)",
    _excerpt("RD-0002.01"), "M",
    "A scoped attacker foothold in a mission operated station is an infrastructure compromise branch; privilege remains limited.",
    "Mission ground station, service, attacker foothold")
add("RD-0002.02", "Compromise Provider Ground Infrastructure", "compromisedInfrastructure(Station)",
    "groundFoothold(Service, Sat), componentOf(Service, Station), groundRole(Station, Sat, provider)",
    _excerpt("RD-0002.02"), "M",
    "Provider station scope distinguishes a third party ground foothold from mission ownership.",
    "Provider ground station, service, attacker foothold")
add("RD-0002", "Use Compromised Infrastructure", "compromisedInfrastructureAvailable(Station)",
    "compromisedInfrastructure(Station)", _excerpt("RD-0002"), "M",
    "A specific compromised station can provide the broader infrastructure resource.",
    "Compromised ground station")


# Initial access conditions preserve the entry object and satellite join. The
# heads represent attack-graph reachability, not a claim of observed execution.
add("HELPER", "Write Reachable Store", "serviceWriteAccess(Store, Sat)",
    "groundRoute(Entry, Store), attackerControls(Cred, credential), credentialScope(Cred, Store, write), stores(Store, Kind, Sat)",
    "", "M", "A write-scoped credential and computed route apply to the same store and satellite.",
    "Entry, ground route, credential scope, store")
add("IA-0001.01", "Poison Software Dependencies", "supplyChainPoisoned(Sat, software_dependency)",
    "initialMode(Sat, pre_launch), serviceWriteAccess(Store, Sat), stores(Store, software_dependency, Sat), componentOf(Store, Supplier), asset(Supplier, supplier)",
    _excerpt("IA-0001.01"), "M", "The attacker can modify a prelaunch dependency in a supplier store feeding this satellite.",
    "Supplier store, software dependency, prelaunch satellite")
add("IA-0001.02", "Poison Delivered Software", "supplyChainPoisoned(Sat, update_package)",
    "initialMode(Sat, pre_launch), serviceWriteAccess(Store, Sat), stores(Store, update_package, Sat)",
    _excerpt("IA-0001.02"), "M", "Write access to a staged update package can alter a delivered software artifact before flight.",
    "Update store, prelaunch satellite")
add("IA-0001.03", "Alter Prelaunch Hardware", "supplyChainPoisoned(Sat, hardware)",
    "initialMode(Sat, pre_launch), componentOf(Unit, Sat), hasInterface(Unit, test_debug), attackerControls(Resource, maintenance_tool), physicalOpportunity(Resource, Unit, test_access)",
    _excerpt("IA-0001.03"), "M", "Physical test access and controlled maintenance equipment provide a preflight hardware manipulation branch.",
    "Prelaunch satellite, hardware test interface, attacker maintenance tool")
for _kind in ("software_dependency", "update_package", "hardware"):
    add("IA-0001", "Enter Through Supply Chain", f"initialAccess(Sat, supply_chain)",
        f"supplyChainPoisoned(Sat, {_kind})", _excerpt("IA-0001"), "M",
        "A specific poisoned supply-chain artifact or component supplies this broader first-access vector.",
        f"Supply chain result {_kind}")

add("IA-0002", "Reach Software Defined Radio", "initialAccess(Sat, software_defined_radio)",
    "attackerControls(Tool, exploit_tool), toolTargetRole(Tool, com), componentOf(Radio, Sat), role(Radio, com), func(Radio, software_defined_radio), hasInterface(Radio, test_debug), attackerControls(Probe, maintenance_tool), physicalOpportunity(Probe, Radio, test_access)",
    _excerpt("IA-0002"), "L", "An applicable tool, actual SDR function, and test access make this a possible entry branch; a design defect is not established.",
    "Spacecraft SDR, debug interface, attacker tool and physical test access")
add("IA-0003", "Enter Via Controlled Neighbor", "initialAccess(TargetSat, crosslink_neighbor)",
    "attackerControls(NeighborSat, satellite), componentOf(NeighborComms, NeighborSat), flow(Crosslink, NeighborComms, TargetComms), flowKind(Crosslink, crosslink), componentOf(TargetComms, TargetSat), link(NeighborComms, TargetComms, Crosslink, rf_frame)",
    _excerpt("IA-0003"), "M", "A controlled neighboring spacecraft has a modeled crosslink and computed frame path to the target.",
    "Attacker satellite, crosslink, target communications")

add("IA-0004.01", "Use Backup Ground Station", "initialAccess(Sat, backup_ground)",
    "groundCommandAccess(Commander, Sat), componentOf(Commander, Station), groundRole(Station, Sat, backup), componentOf(GroundTx, Station), flow(Uplink, GroundTx, SatComms), flowKind(Uplink, uplink), componentOf(SatComms, Sat), link(GroundTx, SatComms, Uplink, rf_frame)",
    _excerpt("IA-0004.01"), "M", "A scoped command foothold and active backup-station uplink provide the alternate ground path.",
    "Backup ground station, command service, uplink")
add("IA-0004.02", "Use Backup Spacecraft Receiver", "initialAccess(Sat, backup_receiver)",
    "attackerControls(Transmitter, rf_transmitter), flow(Uplink, GroundTx, Receiver), flowKind(Uplink, uplink), componentOf(Receiver, Sat), func(Receiver, backup_receive), link(Transmitter, Receiver, Uplink, rf_frame)",
    _excerpt("IA-0004.02"), "M", "The target has a selected backup receive function and the attacker transmitter can reach that receiver.",
    "Attacker transmitter, backup receiver, uplink")
for _kind in ("backup_ground", "backup_receiver"):
    add("IA-0004", "Enter Via Secondary Channel", "initialAccess(Sat, secondary_channel)",
        f"initialAccess(Sat, {_kind})", _excerpt("IA-0004"), "M",
        "The concrete backup path is one OR branch of secondary-channel access.",
        f"Alternate path {_kind}")

add("IA-0005.01", "Observe Proximity Emanations", "initialAccess(Sat, proximity_emanations)",
    "knowledge(Sat, proximity_emissions)", _excerpt("IA-0005.01"), "M",
    "A prior close-range emissions observation yields this information access vector.",
    "Attacker proximity sensor and target emissions")
add("IA-0005.02", "Use Docked Vehicle Interface", "initialAccess(Sat, docking)",
    "attackerControls(Platform, satellite), componentOf(Unit, Sat), hasInterface(Unit, docking_robotic), physicalOpportunity(Platform, Unit, docking)",
    _excerpt("IA-0005.02"), "M", "A controlled platform has computed docking opportunity at an actual modeled interface.",
    "Attacker satellite, target docking interface")
add("IA-0005.03", "Use Grappling Interface", "initialAccess(Sat, grappling)",
    "attackerControls(Platform, satellite), componentOf(Unit, Sat), hasInterface(Unit, docking_robotic), physicalOpportunity(Platform, Unit, proximity)",
    _excerpt("IA-0005.03"), "L", "Close proximity and a robotic interface make contact conceivable; grappling hardware is not explicitly represented.",
    "Attacker satellite, target robotic interface, proximity opportunity")
for _kind in ("proximity_emanations", "docking", "grappling"):
    add("IA-0005", "Approach Spacecraft", "initialAccess(Sat, proximity)",
        f"initialAccess(Sat, {_kind})", _excerpt("IA-0005"), "M",
        "The narrower proximity interaction supplies one parent route.",
        f"Proximity access result {_kind}")

add("IA-0006", "Enter Through Hosted Payload", "initialAccess(Sat, hosted_payload)",
    "missionCommandSubmission(Sat, Uplink), componentOf(Payload, Sat), role(Payload, payload), componentOf(Comms, Sat), flow(Bus, Comms, Payload), carries(Bus, command)",
    _excerpt("IA-0006"), "L", "A command route to a hosted payload is modeled, but a payload-to-host trust crossing still needs verification.",
    "Host spacecraft, payload, internal command flow")

add("IA-0008.01", "Transmit From Rogue Ground", "initialAccess(Sat, rogue_ground)",
    "attackerControls(Transmitter, rf_transmitter), flow(Uplink, GroundTx, SatComms), flowKind(Uplink, uplink), componentOf(SatComms, Sat), link(Transmitter, SatComms, Uplink, rf_frame)",
    _excerpt("IA-0008.01"), "M", "A controlled independent transmitter can place frames on the same target uplink.",
    "Attacker transmitter, spacecraft communications, uplink")
add("IA-0008.02", "Transmit From Rogue Spacecraft", "initialAccess(Sat, rogue_spacecraft)",
    "attackerControls(RogueSat, satellite), componentOf(RogueComms, RogueSat), flow(Crosslink, RogueComms, SatComms), flowKind(Crosslink, crosslink), componentOf(SatComms, Sat), link(RogueComms, SatComms, Crosslink, rf_frame)",
    _excerpt("IA-0008.02"), "M", "The controlled spacecraft has a modeled and computed crosslink to the target.",
    "Attacker spacecraft, crosslink, target communications")
add("IA-0008.03", "Interfere Using Counterspace Asset", "initialAccess(Sat, counterspace_interference)",
    "uplinkJammed(Sat, Flow)", _excerpt("IA-0008.03"), "M",
    "The controlled jammer's effect on this spacecraft uplink is a counterspace access vector.",
    "Attacker jammer, target uplink")
for _kind in ("rogue_ground", "rogue_spacecraft", "counterspace_interference"):
    add("IA-0008", "Enter From Rogue Entity", "initialAccess(Sat, rogue_entity)",
        f"initialAccess(Sat, {_kind})", _excerpt("IA-0008"), "M",
        "The narrower external platform route satisfies the parent rogue-entity category.",
        f"Rogue entity vector {_kind}")

add("IA-0009.01", "Enter Via Mission Collaborator", "initialAccess(Sat, collaborator)",
    "asset(Partner, partner), componentOf(PartnerService, Partner), groundRoute(Entry, PartnerService), attackerControls(Cred, credential), credentialScope(Cred, PartnerService, write), groundPath(PartnerService,MissionService,Route), componentOf(MissionService, Station), groundRole(Station, Sat, Role)",
    _excerpt("IA-0009.01"), "M", "A scoped collaborator service can send attacker-modified material over a modeled mission route.",
    "Partner service, credential, ground route, mission service")
add("IA-0009.02", "Enter Via Vendor", "initialAccess(Sat, vendor)",
    "asset(Vendor, supplier), componentOf(VendorService, Vendor), groundRoute(Entry, VendorService), attackerControls(Cred, credential), credentialScope(Cred, VendorService, write), groundPath(VendorService,MissionService,Route), componentOf(MissionService, Station), groundRole(Station, Sat, Role)",
    _excerpt("IA-0009.02"), "M", "A writable supplier route to the same mission provides the vendor trust path.",
    "Supplier service, credential, mission service route")
add("IA-0009.03", "Enter Via User Segment", "initialAccess(Sat, user_segment)",
    "asset(UserAsset, user_segment), componentOf(UserService, UserAsset), entryPoint(UserService), groundPath(UserService,MissionService,Route), carries(Route, user_tasking), componentOf(MissionService, Station), groundRole(Station, Sat, Role)",
    _excerpt("IA-0009.03"), "L", "A user-tasking route is present, but valid user authority or exploitable input still needs a separate branch.",
    "User segment, tasking route, mission service")
for _kind in ("collaborator", "vendor", "user_segment"):
    add("IA-0009", "Enter Through Trusted Relationship", "initialAccess(Sat, trusted_relationship)",
        f"initialAccess(Sat, {_kind})", _excerpt("IA-0009"), "M",
        "The specified trusted third-party route satisfies this parent category.",
        f"Trusted relationship vector {_kind}")

add("IA-0010", "Use Safe Mode Recovery", "initialAccess(Sat, safe_recovery)",
    "initialMode(Sat, safe), missionCommandSubmission(Sat, Uplink), componentOf(Unit, Sat), safeCallable(Unit, safe_recovery)",
    _excerpt("IA-0010"), "M", "The target is Safe and explicitly exposes the recovery action to a mission command path.",
    "Satellite Safe mode, recovery function, command uplink")
add("IA-0011", "Enter Through Auxiliary Interface", "initialAccess(Sat, auxiliary_device)",
    "componentOf(Unit, Sat), hasInterface(Unit, test_debug), attackerControls(Resource, maintenance_tool), physicalOpportunity(Resource, Unit, test_access)",
    _excerpt("IA-0011"), "M", "A modeled debug interface and physical contact opportunity support auxiliary-device access.",
    "Spacecraft auxiliary interface and attacker maintenance tool")
add("IA-0012", "Enter During Assembly Testing", "initialAccess(Sat, atlo)",
    "initialMode(Sat, pre_launch), componentOf(Unit, Sat), hasInterface(Unit, test_debug), attackerControls(Resource, maintenance_tool), physicalOpportunity(Resource, Unit, test_access)",
    _excerpt("IA-0012"), "M", "Prelaunch mode and explicit test access support an ATLO entry branch.",
    "Prelaunch satellite, test interface, attacker maintenance tool")
add("IA-0013", "Enter Payload From Host Command", "initialAccess(Sat, host_spacecraft)",
    "missionCommandSubmission(Sat, Uplink), componentOf(Payload, Sat), role(Payload, payload), componentOf(Comms, Sat), flow(Bus, Comms, Payload), carries(Bus, command)",
    _excerpt("IA-0013"), "L", "Host commanding reaches a hosted payload, but host compromise and payload acceptance are conditional.",
    "Host spacecraft command path and hosted payload")
add("IA-0007.01", "Deliver Altered On Orbit Update", "initialAccess(Sat, on_orbit_update)",
    "groundWriteAccess(Store, Sat), stores(Store, update_package, Sat), groundPath(Store,GroundTx,Route), carries(Route, update_package), flow(PackageFlow, GroundTx, SatComms), carries(PackageFlow, update_package), componentOf(SatComms, Sat), link(GroundTx, SatComms, PackageFlow, rf_frame), componentOf(UpdateUnit, Sat), func(UpdateUnit, software_update), flow(Bus, SatComms, UpdateUnit), carries(Bus, update_package)",
    _excerpt("IA-0007.01"), "M", "A writable update store and continuous routed package path reach a modeled on-orbit update consumer.",
    "Update store, ground route, update uplink, spacecraft update consumer")


# Exfiltration: file copies, captured traffic, and side-channel observations
# remain separate states, including when they concern the same satellite.
add("HELPER", "Read Reachable Data Store", "serviceReadAccess(Store, Sat)",
    "groundRoute(Entry, Store), attackerControls(Cred, credential), credentialScope(Cred, Store, read), stores(Store, Kind, Sat)",
    "", "M", "The credential and route identify the same reachable store and subject satellite.",
    "Entry, ground route, scoped credential, data store")
for _kind, _resource_type, _interface, _opportunity in [
    ("power", "power_probe", "power_exposure", "power_observation"),
    ("em", "em_receiver", "em_exposure", "em_observation"),
    ("thermal", "thermal_sensor", "thermal_exposure", "thermal_observation"),
]:
    add("HELPER", "Observe " + _kind.upper() + " Side Channel",
        f"sideChannelObservable(Observer, Processor, {_kind})",
        f"attackerControls(Observer, {_resource_type}), physicalOpportunity(Observer, Processor, {_opportunity}), hasInterface(Processor, {_interface})",
        "", "M", "A controlled instrument requires computed opportunity and an actual exposure interface.",
        f"Attacker {_resource_type}, processor {_interface}")
    add("HELPER", "Observe Orbital " + _kind.upper() + " Side Channel",
        f"sideChannelObservable(Platform, Processor, {_kind})",
        f"attackerControls(Platform, satellite), componentOf(Instrument, Platform), attackerControls(Instrument, {_resource_type}), physicalOpportunity(Platform, Processor, {_opportunity}), hasInterface(Processor, {_interface})",
        "", "M", "A controlled orbital platform must carry a controlled matching instrument.",
        f"Attacker satellite, mounted {_resource_type}, processor exposure")

for _tech, _kind in [
    ("EXF-0002.01", "power"),
    ("EXF-0002.02", "em"),
    ("EXF-0002.05", "thermal"),
]:
    add(_tech, "Extract " + _kind.upper() + " Side Channel", f"sideChannelData(Sat, {_kind})",
        f"sideChannelObservable(Observer, Processor, {_kind}), componentOf(Processor, Sat), authProcessorFor(Processor, Flow)",
        _excerpt(_tech), "M", "The observed processor belongs to this satellite and is tied to an identified authentication flow.",
        f"Authentication processor, flow, {_kind} observation")
add("EXF-0002.03", "Analyze Traffic Pattern", "sideChannelData(Sat, traffic)",
    "observedUplink(Sat, Flow)", _excerpt("EXF-0002.03"), "M",
    "Captured uplink traffic supports a traffic-pattern analysis branch without payload decryption.",
    "Uplink and attacker RF receiver")
add("EXF-0002.03", "Analyze Downlink Pattern", "sideChannelData(Sat, traffic)",
    "observedDownlink(Sat, Flow)", _excerpt("EXF-0002.03"), "M",
    "Captured downlink traffic is a separate traffic-analysis source.",
    "Downlink and attacker RF receiver")
add("EXF-0002.04", "Measure Protocol Timing", "sideChannelData(Sat, timing)",
    "observedUplink(Sat, Uplink), observedDownlink(Sat, Downlink)",
    _excerpt("EXF-0002.04"), "L", "Both directions are observable, but request-response pairing and timing measurement remain inferred.",
    "Uplink and downlink receivers for one satellite")
for _kind in ("power", "em", "thermal", "traffic", "timing"):
    add("EXF-0002", "Extract Side Channel Data", "knowledge(Sat, side_channel)",
        f"sideChannelData(Sat, {_kind})", _excerpt("EXF-0002"), "M",
        "A specific side-channel observation supplies the broader exfiltration category.",
        f"Side channel {_kind}")

add("EXF-0003.01", "Capture Uplink Data", "capturedTraffic(Sat, Flow, command)",
    "observedUplink(Sat, Flow)", _excerpt("EXF-0003.01"), "M",
    "The attacker-controlled receiver has a computed capture path to the same uplink.",
    "Uplink flow and RF receiver")
for _kind in ("status_event", "payload_science", "telemetry"):
    add("EXF-0003.02", "Capture Downlink Data", f"capturedTraffic(Sat, Flow, {_kind})",
        f"observedDownlink(Sat, Flow), carries(Flow, {_kind})", _excerpt("EXF-0003.02"), "M",
        "The downlink content category is tied to the flow captured for this satellite.",
        f"Downlink flow carrying {_kind}")
add("EXF-0003", "Capture Mission Uplink", "knowledge(Sat, intercepted_traffic)",
    "capturedTraffic(Sat, Flow, command)", _excerpt("EXF-0003"), "M",
    "The command-traffic child supplies a signal-interception branch.",
    "Captured uplink command flow")
for _kind in ("status_event", "payload_science", "telemetry"):
    add("EXF-0003", "Capture Mission Downlink", "knowledge(Sat, intercepted_traffic)",
        f"capturedTraffic(Sat, Flow, {_kind})", _excerpt("EXF-0003"), "M",
        "A captured downlink category supplies a separate interception branch.",
        f"Captured downlink {_kind}")

add("EXF-0004", "Use Secondary Downlink", "exfilPath(Sat, out_of_band)",
    "initialAccess(Sat, secondary_channel), componentOf(Radio, Sat), func(Radio, contingency_link), flow(Downlink, Radio, GroundRx), flowKind(Downlink, downlink), attackerControls(Receiver, rf_receiver), link(Radio, Receiver, Downlink, rf_frame)",
    _excerpt("EXF-0004"), "M", "An explicitly modeled contingency radio and receivable separate downlink support this exfiltration path.",
    "Secondary spacecraft radio, downlink, attacker receiver")
add("EXF-0005", "Collect Proximity Leakage", "sideChannelData(Sat, proximity)",
    "knowledge(Sat, proximity_emissions)", _excerpt("EXF-0005"), "M",
    "A prior close-range emission collection provides this proximity exfiltration route.",
    "Attacker proximal sensor, spacecraft emission")
for _tech, _radio_func, _kind in [
    ("EXF-0006.01", "software_defined_radio", "sdr"),
    ("EXF-0006.02", "transponder", "transponder"),
]:
    add(_tech, "Redirect Radio Output", f"exfilPath(Sat, {_kind})",
        f"missionCommandSubmission(Sat, Uplink), componentOf(Radio, Sat), func(Radio, {_radio_func}), func(Radio, configuration_write), flow(Downlink, Radio, GroundRx), flowKind(Downlink, downlink), observedDownlink(Sat, Downlink)",
        _excerpt(_tech), "L", "A radio configuration function and attacker capture route exist, but acceptance of the specific retune command is conditional.",
        f"Spacecraft {_radio_func}, command uplink, downlink receiver")
    add("EXF-0006", "Use Altered Radio Configuration", "exfilPath(Sat, modified_communications)",
        f"exfilPath(Sat, {_kind})", _excerpt("EXF-0006"), "M",
        "A specific altered radio path satisfies the broader communications-configuration branch.",
        f"Modified {_kind} path")

add("EXF-0008", "Copy Development Artifacts", "attackerDataCopy(Sat, Kind, Store)",
    "serviceReadAccess(Store, Sat), componentOf(Store, Supplier), asset(Supplier, supplier), stores(Store, Kind, Sat)",
    _excerpt("EXF-0008"), "M", "The attacker has scoped read access to a supplier development store holding this satellite's artifact.",
    "Supplier development store and data category")
add("EXF-0009", "Copy Partner Artifacts", "attackerDataCopy(Sat, Kind, Store)",
    "serviceReadAccess(Store, Sat), componentOf(Store, Partner), asset(Partner, partner), stores(Store, Kind, Sat)",
    _excerpt("EXF-0009"), "M", "A separately compromised partner service yields a same-subject artifact copy.",
    "Partner data store and scoped read credential")
add("EXF-0010", "Collect Payload Channel", "capturedTraffic(Sat, Downlink, payload_science)",
    "initialAccess(Sat, hosted_payload), componentOf(Payload, Sat), role(Payload, payload), flow(Downlink, Payload, GroundRx), flowKind(Downlink, downlink), carries(Downlink, payload_science), attackerControls(Receiver, rf_receiver), link(Payload, Receiver, Downlink, rf_frame)",
    _excerpt("EXF-0010"), "M", "A hosted payload foothold and separate payload downlink are both required for this collection path.",
    "Hosted payload, payload downlink, attacker receiver")


# Lateral movement carries the reached component or destination satellite as
# an argument so later techniques cannot silently jump between vehicles.
add("LM-0001", "Traverse Hosted Payload Gateway", "lateralReach(Sat, Target)",
    "initialAccess(Sat, hosted_payload), componentOf(Payload, Sat), role(Payload, payload), flow(Bus, Payload, Target), carries(Bus, bus_frame), componentOf(Target, Sat)",
    _excerpt("LM-0001"), "M", "A compromised hosted payload has an actual directed internal bus route to the target component.",
    "Hosted payload, target subsystem, bus flow")
add("LM-0002", "Traverse Flat Bus", "lateralReach(Sat, Target)",
    "initialAccess(Sat, hosted_payload), componentOf(Payload, Sat), role(Payload, payload), flow(Bus, Payload, Target), carries(Bus, bus_frame), flowProtection(Bus, bus_source_auth, not_used), componentOf(Target, Sat)",
    _excerpt("LM-0002"), "M", "The target shares a bus path from the controlled payload and source authentication is explicitly absent.",
    "Hosted payload, bus flow, source-authentication setting")
add("LM-0003", "Hop Across Crosslink", "lateralReach(TargetSat, TargetComms)",
    "initialAccess(TargetSat, crosslink_neighbor), componentOf(TargetComms, TargetSat), flow(Crosslink, NeighborComms, TargetComms), flowKind(Crosslink, crosslink)",
    _excerpt("LM-0003"), "M", "A previously derived controlled-neighbor access route terminates at the same target communications component.",
    "Source and destination spacecraft communications, crosslink")
add("LM-0004", "Traverse Docking Interface", "lateralReach(Sat, Target)",
    "initialAccess(Sat, docking), componentOf(DockUnit, Sat), hasInterface(DockUnit, docking_robotic), flow(InterfaceFlow, DockUnit, Target), componentOf(Target, Sat)",
    _excerpt("LM-0004"), "M", "Docking access and a directed interface flow can reach the target component.",
    "Docking interface, internal data flow, target subsystem")
add("LM-0005", "Escape Virtual Partition", "lateralReach(Sat, Target)",
    "initialAccess(Sat, hosted_payload), componentOf(Source, Sat), componentOf(Target, Sat), role(Source, virtual_partition), role(Target, virtual_partition), flow(Shared, Source, Target), flowProtection(Shared, partition_isolation, not_used)",
    _excerpt("LM-0005"), "L", "A shared partition route and explicitly absent isolation make escape possible; an actual hypervisor flaw is not proven.",
    "Source and target virtual partitions, shared flow, isolation setting")
add("LM-0006.01", "Traverse Rideshare Interface", "lateralReach(Sat, Target)",
    "initialMode(Sat, pre_launch), initialAccess(Sat, atlo), componentOf(Rideshare, Sat), role(Rideshare, rideshare_payload), flow(Shared, Rideshare, Target), componentOf(Target, Sat)",
    _excerpt("LM-0006.01"), "L", "The modeled shared integration flow permits a rideshare pivot before separation; isolation is not independently verified.",
    "Prelaunch satellite, rideshare payload, shared interface flow")
add("LM-0006", "Traverse Launch Interface", "lateralReach(Sat, Target)",
    "initialAccess(Sat, atlo), componentOf(TestUnit, Sat), hasInterface(TestUnit, test_debug), flow(InterfaceFlow, TestUnit, Target), componentOf(Target, Sat)",
    _excerpt("LM-0006"), "M", "An ATLO foothold and explicit directed test flow reach the target component.",
    "ATLO test interface and internal target flow")
add("LM-0007", "Traverse With Scoped Credential", "lateralReach(Sat, Service)",
    "groundCredentialMove(Gateway, Service), componentOf(Service, Station), groundRole(Station, Sat, Role)",
    _excerpt("LM-0007"), "M", "A login at the gateway and its explicit session scope allow traversal to this mission ground service; the satellite remains the mission context.",
    "Authenticated ground gateway, scoped session, directed DFD path and mission ground service")


# Persistence is a state with a concrete re-entry surface; it is not treated
# as an impact merely because a key or credential exists.
add("PER-0001", "Persist In Boot Memory", "persistentAccess(Sat, memory)",
    "initialAccess(Sat, on_orbit_update), groundWriteAccess(Store, Sat), stores(Store, boot_image, Sat), componentOf(Boot, Sat), func(Boot, boot_image_load)",
    _excerpt("PER-0001"), "M", "A writable boot image and actual boot-load function support persistence across a later restart.",
    "Boot image store, spacecraft boot loader, update path")
add("PER-0002.01", "Keep Hardware Backdoor", "persistentAccess(Sat, hardware_backdoor)",
    "supplyChainPoisoned(Sat, hardware), componentOf(Unit, Sat), hasInterface(Unit, test_debug)",
    _excerpt("PER-0002.01"), "M", "Preflight hardware manipulation and a lasting test interface provide a re-entry branch.",
    "Preflight hardware supply chain and test interface")
for _kind in ("software_dependency", "update_package"):
    add("PER-0002.02", "Keep Software Backdoor", "persistentAccess(Sat, software_backdoor)",
        f"supplyChainPoisoned(Sat, {_kind}), componentOf(Loader, Sat), func(Loader, software_package_load)",
        _excerpt("PER-0002.02"), "M", "A poisoned software artifact and load function can install a persistent code path.",
        f"Poisoned {_kind} and spacecraft loader")
for _kind in ("hardware_backdoor", "software_backdoor"):
    add("PER-0002", "Maintain Backdoor Access", "persistentAccess(Sat, backdoor)",
        f"persistentAccess(Sat, {_kind})", _excerpt("PER-0002"), "M",
        "A concrete hardware or software backdoor is one parent persistence route.",
        f"Backdoor state {_kind}")
add("PER-0003", "Maintain Ground Presence", "persistentGroundAccess(Service, Sat)",
    "groundFoothold(Service, Sat), entryPoint(Entry), groundPath(Entry,Service,Route)",
    _excerpt("PER-0003"), "M", "A scoped foothold in reachable mission ground infrastructure can support repeated access.",
    "Mission ground service and Entry route")
add("PER-0004", "Persist Through Rekey", "persistentAccess(Sat, rekey)",
    "missionCommandSubmission(Sat, Uplink), componentOf(KeyUnit, Sat), func(KeyUnit, rekey), attackerKeyMaterial(Sat)",
    _excerpt("PER-0004"), "L", "The command path, rekey function, and key material exist, but acceptance of a key replacement remains conditional.",
    "Rekey-capable spacecraft unit, command path, acquired key material")
add("PER-0005", "Persist With Credential", "persistentGroundAccess(Service, Sat)",
    "attackerControls(Cred, credential), credentialScope(Cred, Service, login), groundRoute(Entry, Service), componentOf(Service, Station), groundRole(Station, Sat, Role)",
    _excerpt("PER-0005"), "M", "A held valid credential can provide recurring service access within its explicit scope.",
    "Attacker credential, Entry route, mission service")


from sparta_rules.v2_remaining import register_remaining

register_remaining(add, INDEX)

from sparta_rules.v2_bridges import register_bridges

register_bridges(add, INDEX)

# Keep previously published V2 IDs stable while retiring the unused VPN-only
# rule. The generic session rules below replace its behavior.
assert _NEXT_RULE_ID == 566
_NEXT_RULE_ID = 567

add("HELPER", "Check Uplink Contact And Key Scope", "uplinkContactWithKey(Sat, Uplink, Comms)",
    "attackerKeyForFlow(Sat, Uplink), flowKind(Uplink, uplink), flowProtection(Uplink, source_auth, used), "
    "flow(Uplink, GroundTx, Comms), componentOf(Comms, Sat), attackerControls(Tx, rf_transmitter), "
    "link(Tx, Comms, Uplink, rf_frame)",
    "", "H", "Both consumers use the same flow, receiving component, satellite, key scope and modeled frame contact.",
    "Shared premises of V2-0552 and V2-0553")

add("HELPER", "Check Direct Onboard Command Flow", "onboardCommandDelivery(Sat, From, To)",
    "componentOf(From, Sat), componentOf(To, Sat), flow(Flow, From, To), carries(Flow, command)",
    "", "H", "The original direct command flow connects components of the same spacecraft.",
    "DFD command flow and endpoint ownership")
add("HELPER", "Check Onboard Command Relay Route", "onboardCommandDelivery(Sat, From, To)",
    "componentOf(From, Sat), componentOf(To, Sat), onboardCommandRoute(Sat, From, To, Route)",
    "", "H", "The DFD generator checks the direction, command type, ownership and continuation of the recorded legs.",
    "Verified onboard command route and endpoint ownership")

# A credential can be held without being valid at the current node. Login is
# distinct from later use of that session to cross a ground-service boundary.
add("HELPER", "Log In At Entry", "authenticatedAt(Cred, Node)",
    "entryPoint(Node), attackerControls(Cred, credential), credentialScope(Cred, Node, login)",
    "", "H", "An attacker-selected Entry and a held login credential for that same node establish a login there.",
    "Entry and attacker credential scope")
add("HELPER", "Log In At Reachable Ground Service", "authenticatedAt(Cred, Node)",
    "groundRoute(Entry, Node), attackerControls(Cred, credential), credentialScope(Cred, Node, login)",
    "", "H", "A ground route exposes the service login; the credential must be valid at that service.",
    "Ground route and attacker credential scope")
add("HELPER", "Log In After Ground Session Move", "authenticatedAt(Cred, Node)",
    "groundCredentialMove(From, Node), attackerControls(Cred, credential), credentialScope(Cred, Node, login)",
    "", "M", "A later login uses a separately valid credential after the prior session reached this node.",
    "Previous ground move and target login scope")
add("HELPER", "Move Through Direct Ground Flow", "groundCredentialMove(Gateway, Next)",
    "authenticatedAt(Cred, Gateway), groundSessionScope(Cred, Gateway, Next), flow(Flow, Gateway, Next), componentOf(Gateway, FromStation), asset(FromStation, ground_station), componentOf(Next, ToStation), asset(ToStation, ground_station)",
    "", "M", "A directed ground DFD flow and this same login session's explicit destination scope allow traversal. Flow alone does not grant access.",
    "Login, session scope and directed ground DFD flow")
add("HELPER", "Move Through Calculated Ground Route", "groundCredentialMove(Gateway, Next)",
    "authenticatedAt(Cred, Gateway), groundSessionScope(Cred, Gateway, Next), groundPath(Gateway,Next,Route), componentOf(Gateway, FromStation), asset(FromStation, ground_station), componentOf(Next, ToStation), asset(ToStation, ground_station)",
    "", "M", "A calculated ground route may span intermediate DFD elements, but the logged-in session must explicitly admit the destination.",
    "Login, session scope and calculated ground route")

# A user-segment ground service has a concrete downstream target without a
# spacecraft mission role. Keep the same groundFoothold/2 predicate while
# binding its second argument to that target; satellite branches still bind
# their second argument through groundRole/3.
add("LM-0007", "Traverse Ground Service With Scoped Session", "groundLateralReach(Gateway, Next)",
    "groundCredentialMove(Gateway, Next)",
    "the adversary invokes gateways that bridge domains", "M",
    "The credentialed session moves from a ground gateway to the expressly permitted next service; this does not grant read, write or command rights there.",
    "Authenticated ground gateway and scoped ground movement")
add("IA-0007", "Enter Reached Ground Service", "groundFoothold(Service, Target)",
    "groundLateralReach(Gateway, Service), dataPath(Service, Target, command), componentOf(Target, UserAsset), asset(UserAsset, user_segment)",
    "Compromising the ground segment gives an adversary the most direct path to first execution against a spacecraft.", "L",
    "A credentialed move reaches the ground service responsible for the named user terminal through a command data path. This binds the attack target without implying service write or command authority or spacecraft compromise.",
    "Reached ground management service and directed command path to user terminal")

# Preserve the previously supported alternative: a valid credential can be
# presented directly to a reachable destination service. It is separate from
# using a session opened at a gateway to traverse into another service.
add("LM-0007", "Enter Reachable Ground Service With Credential", "lateralReach(Sat, Service)",
    "authenticatedAt(Cred, Service), groundRoute(Entry, Service), componentOf(Service, Station), groundRole(Station, Sat, Role)",
    _excerpt("LM-0007"), "M", "A reachable mission service accepts a credential scoped to its own login; this retains the original direct-login branch.",
    "Direct ground route and destination login for a satellite mission")

# Keep the three reviewed C1-D clauses in the builder so regeneration does not
# discard the already deployed runtime rules.
add("RD-0004.02", "Stage Wiper With Ground Foothold", "payloadStaged(Target, Service, wiper)",
    "groundFoothold(Service, Target), cyberCapability(Payload, wiper)",
    _excerpt("RD-0004.02"), "M", "A reached ground service and prepared wiper support staging for the named target.",
    "Ground foothold and prepared wiper")
add("RD-0003.01", "Obtain Wiper Payload", "cyberCapability(Payload, wiper)",
    "attackerControls(Payload, wiper)",
    _excerpt("RD-0003.01"), "M", "An explicitly held wiper can supply the prepared capability.",
    "Attacker starting resource")
add("EX-0010.02", "Run Staged Wiper By Management Command", "maliciousCodeEffect(Target, wiper)",
    "payloadStaged(Target, _Service, wiper), func(Target, management_payload_execution)",
    _excerpt("EX-0010.02"), "M", "The staged wiper runs only where the target supports management payload execution.",
    "Staged payload and target execution function")

# User-originated requests can enter a ground control service without a
# spacecraft mission role.  This is a separate IA-0009.03 user-plane branch;
# the existing user-tasking-to-satellite clause remains intact.
add("IA-0009.03", "Enter Ground Control Service From User Segment",
    "initialAccess(GroundDomain, user_segment)",
    "entryPoint(Entry), componentOf(Entry, UserSegment), asset(UserSegment, user_segment), "
    "groundPath(Entry, ControlService, Route), carries(Route, user_request), "
    "componentOf(ControlService, GroundDomain), asset(GroundDomain, ground_service), "
    "func(ControlService, control_plane_input)",
    "craft user-plane messages that traverse gateways into control or management planes", "M",
    "A selected user-segment entry can deliver a user request through a calculated ground path to a control-plane input. This establishes an ingress opportunity, not compromise of the service or spacecraft.",
    "User entry, typed request route, ground control service")

# EX-0013 describes flooding of communication or processing paths generally.
# The same flooding/2 head records the possible ground request flood. Satellite
# consequence rules explicitly require a satellite asset; this ground branch
# alone does not prove overload or altered spacecraft command/data delivery.
add("EX-0013", "Flood Ground Request Processing Path",
    "flooding(GroundDomain, ControlService)",
    "initialAccess(GroundDomain, user_segment), "
    "entryPoint(Entry), componentOf(Entry, UserSegment), asset(UserSegment, user_segment), "
    "groundPath(Entry, ControlService, Route), carries(Route, user_request), "
    "componentOf(ControlService, GroundDomain), asset(GroundDomain, ground_service), "
    "func(ControlService, control_plane_input)",
    "Flooding overwhelms a communication or processing path by injecting traffic at rates or patterns the system cannot comfortably absorb.",
    "M", "The attacker can send repeated user requests through the selected entry and calculated route to a ground control input. This attack-graph step does not prove observed overload, service denial or changed spacecraft data delivery.",
    "User request route and ground processing input")

# EX-0013 is the attack method.  IMP-0011 is a possible effect where a flooded
# admission service is on the subscriber's response path and that subscriber
# has a modeled data flow to a spacecraft.  No separate outcome helper is
# needed; this clause does not claim that every flood succeeds.
add("IMP-0011", "Interrupt Subscriber Uplink Data Flow",
    "impact(Terminal, 'IMP-0011')",
    "flooding(GroundDomain, ControlService), "
    "groundPath(ControlService, Terminal, ReplyRoute), "
    "carries(ReplyRoute, network_admission), "
    "componentOf(Terminal, UserSegment), asset(UserSegment, user_segment), "
    "flow(UserFlow, Terminal, SatComms), flowKind(UserFlow, uplink), "
    "carries(UserFlow, DataKind), "
    "componentOf(SatComms, Sat), asset(Sat, satellite)",
    "availability, timing, sequence, or duplication of commands or data as they move within, to, or from a spacecraft",
    "M",
    "Flooding an admission service can interrupt the subscriber's modeled uplink when the service response controls that subscriber's network access. This is a possible flow availability impact, not a claim of satellite impairment or verified RF contact time.",
    "Flooded subscriber admission path and satellite uplink data flow")


# H is reserved for a direct typed-state implication supported by the IMP or
# parent definition. Conditional delivery, flaw applicability and mission
# specific effect remain M or L even when their predicate dependency is sound.
for _rule in RULES:
    _tech, _body = _rule["tech"], _rule["body"]
    if (_tech == "IMP-0009" and _body.startswith("onboardValueChanged(Sat,")) or (
        _tech == "IMP-0010" and _body in {
            "onboardValueChanged(Sat, payload_data)",
            "spoofedInput(Sat, sensor_data)",
            "spoofedInput(Sat, pnt)",
            "evasionValueChanged(Sat, received_commands)",
        }
    ) or (_tech == "IMP-0012" and _body.startswith(("codeAltered(Sat,", "malwareInstalled(Sat)"))) or (
        _tech == "IMP-0014" and _body in {
            "onboardValueChanged(Sat, clock)",
            "spoofedInput(Sat, time)",
            "spoofedInput(Sat, pnt)",
        }
    ) or (_tech == "EX-0016" and _body.startswith(("uplinkJammed(", "downlinkJammed(", "pntJammed("))):
        _rule["confidence"] = "H"


def build() -> None:
    primitive = (ROOT / "sparta_rules/primitive_declarations.P").read_text(encoding="utf-8")
    declared = set(re.findall(r"^primitive\((\w+)\(", primitive, re.M))
    heads = {re.match(r"(\w+)\(", r["head"]).group(1) for r in RULES}
    for r in RULES:
        for pred in re.findall(r"\b([a-z]\w*)\(", r["body"]):
            if pred not in declared | heads:
                raise ValueError(f"Undeclared body predicate {pred} in {r['id']}")
        unquote = lambda value: re.sub(r"'(?:[^']|'')*'", "", value)
        head_vars = set(re.findall(r"\b[A-Z][A-Za-z0-9_]*\b", unquote(r["head"])))
        body_vars = set(re.findall(r"\b[A-Z][A-Za-z0-9_]*\b", unquote(r["body"])))
        if head_vars - body_vars:
            raise ValueError(f"Unbound head variables in {r['id']}: {head_vars-body_vars}")
    declarations = sorted({(m.group(1), len(m.group(2).split(",")))
                           for r in RULES if (m := re.fullmatch(r"(\w+)\((.*)\)", r["head"]))})
    lines = ["% SPARTA MulVAL rules v2. This file contains only reviewed executable clauses.",
             "% A derived impact is attack-graph reachability, not observed mission damage.",
             "% Rule-by-rule evidence and coverage status are in the companion workbook.",
             primitive.rstrip(), ""]
    lines += [f"derived({name}({','.join('_'+str(i) for i in range(arity))}))." for name, arity in declarations]
    lines += [f":- table {name}/{arity}." for name, arity in declarations]
    lines.append("")
    for r in RULES:
        block = [f"% {r['id']} {r['tech']} {r['url']}",
                 "interaction_rule(",
                 f"  ({r['head']} :-",
                 "    " + format_body(r["body"]) + "),",
                 f"  rule_desc('{r['label']}', 1))."]
        lines += block + [""]
        r["rule"] = "\n".join(block)
    (ROOT / "satval_rules_v2.P").write_text("\n".join(lines), encoding="utf-8")
    out = ROOT / "outputs/01a230a3-292e-7120-9d10-c47b92441870"
    out.mkdir(parents=True, exist_ok=True)
    (out / "satval_v2_rule_catalog.json").write_text(json.dumps(RULES, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"rules={len(RULES)} techniques={len({r['tech'] for r in RULES if r['tech'] != 'HELPER'})}")


if __name__ == "__main__":
    build()
