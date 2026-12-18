"""Conditioned cross-technique branches found in the GT and edge review."""
from __future__ import annotations


def register_bridges(add, index):
    def first_sentence(tech):
        description = index[tech]["description"]
        end = description.find(". ")
        return description[:end + 1] if end >= 0 else description

    # EX-0012.07 includes several distinct propulsion parameters. Only its
    # safing-limit branch can support a change of actual operating mode.
    add("EX-0012.07", "Change Propulsion Safety Limit",
        "propulsionSafetyLimitChanged(Sat, Propulsion)",
        "writableUnit(Sat, Propulsion), role(Propulsion, propulsion), func(Propulsion, propulsion_safety_limit)",
        "tank pressure/temperature thresholds, leak-detection limits", "M",
        "The attack selects a writable propulsion safety threshold, rather than an arbitrary propulsion value.",
        "Propulsion component and selected safety-limit function")
    add("HELPER", "Propulsion Fault Changes Mode", "safeModeInduced(Sat)",
        "propulsionSafetyLimitChanged(Sat, Propulsion), initialMode(Sat, operational), flow(StatusFlow, Propulsion, Fdir), carries(StatusFlow, status_event), componentOf(Fdir, Sat), func(Fdir, propulsion_fault_safing)",
        "trigger protective sequences at inopportune times", "L",
        "The same spacecraft has a propulsion status path into an FDIR function that enters protective mode. This is a possible attack-graph effect, not a measured transition on a real vehicle.",
        "Propulsion status flow and fault response function", evidence_tech="EX-0012.07")

    # The GT case C1-D has an AND requirement: a ground foothold and a cyber
    # capability both contribute to a payload staged in a writable service.
    add("IA-0007", "Enter Laterally Reached Ground Service",
        "groundFoothold(Service, Sat)",
        "lateralReach(Sat, Service), componentOf(Service, Station), groundRole(Station, Sat, Role)",
        "Compromising the ground segment gives an adversary the most direct path to first execution against a spacecraft.", "L",
        "A lateral login to this mission service is a ground foothold; it conveys no read or write scope by itself.",
        "Same reached mission service and ground station")
    add("RD-0004.02", "Stage Payload With Ground Foothold",
        "payloadStaged(Sat, Service)",
        "groundFoothold(Service, Sat), groundWriteAccess(Service, Sat), cyberCapability(Payload, exploit_tool)",
        "On compromised or leased infrastructure, they stage these items where execution will be fastest", "M",
        "Staging requires all three facts on the same service and mission: foothold, actual write permission, and prepared payload.",
        "Ground service with write scope and attack payload")

    # GT C2 uses an active rogue-ground interception branch. Passive uplink
    # reception remains an independent OR branch in the original rules.
    add("EXF-0003.01", "Capture Through Rogue Ground Session",
        "capturedTraffic(Sat, Uplink, command)",
        "initialAccess(Sat, rogue_ground), observedUplink(Sat, Uplink), flow(Uplink, GroundTx, Comms), componentOf(Comms, Sat)",
        "By receiving or tapping the uplink path, the adversary collects telecommand frames", "M",
        "The rogue ground session and captured uplink refer to the same spacecraft and flow; this is an alternative to passive reception.",
        "Rogue ground session and observed mission uplink")
    add("EX-0001.01", "Retransmit Captured Command",
        "replaySubmitted(Sat, Uplink)",
        "capturedTraffic(Sat, Uplink, command), attackerControls(Transmitter, rf_transmitter), flow(Uplink, GroundTx, Comms), componentOf(Comms, Sat), link(Transmitter, Comms, Uplink, rf_frame)",
        "Threat actors may resend authentic-looking telecommands that were previously accepted by the spacecraft.", "L",
        "The captured command is retransmitted on the same uplink. Whether the receiver accepts it again depends on the timing, counter and mode conditions in the description.",
        "Captured uplink frame and compatible attacker transmitter")

    # The actual changed value is already typed in these DE subtechnique
    # results. The IMP branch consumes that typed result, not mere access.
    for mode in ("receiver_mode", "downlink_mode"):
        add("IMP-0008", "Change Communications Operating Mode",
            "impact(Sat, 'IMP-0008')", f"evasionValueChanged(Sat, {mode})",
            "It applies when the actual operating condition changes.", "M",
            f"DE changed the actual {mode} operating state of a spacecraft subsystem.",
            f"Changed communications mode {mode}")
    for setting in ("receiver_strength", "receiver_lock", "downlink_mode", "watchdog"):
        add("IMP-0009", "Change Onboard Control Setting",
            "impact(Sat, 'IMP-0009')", f"evasionValueChanged(Sat, {setting})",
            first_sentence("IMP-0009"), "M",
            f"The {setting} value is an authoritative onboard setting after the attack.",
            f"Changed onboard setting {setting}")
    add("IMP-0014", "Bias Onboard Clock",
        "impact(Sat, 'IMP-0014')", "evasionValueChanged(Sat, system_clock)",
        first_sentence("IMP-0014"), "H",
        "The DE result is a changed system clock, which directly changes the onboard time reference.",
        "Changed spacecraft clock")
    add("IMP-0012", "Inject Code In Trusted Process",
        "impact(Sat, 'IMP-0012')", "maliciousCodeEffect(Sat, process_injection)",
        first_sentence("IMP-0012"), "H",
        "Injected attacker code changes the implementation executed by the trusted telemetry process.",
        "Changed trusted process implementation")

    # The sensor-value branches are narrower than a generic propulsion or
    # electrical-power parameter edit. The same typed sensor-data result can
    # then be reused by the existing IMP-0010 rule.
    add("EX-0012.07", "Alter Propulsion Sensor Reading",
        "spoofedInput(Sat, sensor_data)",
        "writableUnit(Sat, Propulsion), role(Propulsion, propulsion), func(Propulsion, pressure_sensor_value_write)",
        "False pressure or temperature readings can cause autonomous venting or lockouts", "M",
        "This branch edits a sensed propulsion value specifically, rather than any propulsion setting.",
        "Writable propulsion sensor-value function")
    add("EX-0012.09", "Alter Reported Energy Reading",
        "spoofedInput(Sat, sensor_data)",
        "writableUnit(Sat, Power), role(Power, eps), func(Power, energy_state_report_write)",
        "misreport remaining energy", "M",
        "This branch changes the reported energy measurement, rather than every EPS setting.",
        "Writable EPS energy-report function")

    # Mode transitions from spoofing, wiping, or power-limit changes require a
    # drawn path into a protection function on the same spacecraft.
    add("EX-0014.02", "Forge Bus Safing Input", "safeModeInduced(Sat)",
        "lateralReach(Sat, Source), flow(Bus, Source, Fdir), carries(Bus, status_event), componentOf(Source, Sat), componentOf(Fdir, Sat), func(Fdir, bus_fault_safing), initialMode(Sat, operational)",
        "mode changes", "L",
        "The forged bus status reaches a specific FDIR safing function. This is a conditional mode-transition scenario.",
        "Reached bus source and FDIR status flow")
    add("EX-0014.03", "Forge Sensor Safing Input", "safeModeInduced(Sat)",
        "lateralReach(Sat, Source), flow(SensorFlow, Source, Fdir), carries(SensorFlow, sensor_data), componentOf(Source, Sat), componentOf(Fdir, Sat), func(Fdir, sensor_fault_safing), initialMode(Sat, operational)",
        "mode switches", "L",
        "The forged sensor input reaches a specific FDIR safing function on this spacecraft.",
        "Reached sensor source and FDIR sensor flow")
    add("EX-0010.02", "Wipe Fault Data Before Safing", "safeModeInduced(Sat)",
        "maliciousCodeEffect(Sat, wiper), stores(Store, health_log, Sat), flow(HealthFlow, Store, Fdir), carries(HealthFlow, status_event), componentOf(Fdir, Sat), func(Fdir, missing_health_data_safing), initialMode(Sat, operational)",
        "autonomy enters safing", "L",
        "Wiped health data can trigger safing only when this FDIR function consumes that missing data.",
        "Health log store and FDIR status flow")
    add("EX-0012.09", "Alter Power Safety Limit", "powerSafetyLimitChanged(Sat, Power)",
        "writableUnit(Sat, Power), role(Power, eps), func(Power, power_safety_limit)",
        "repeated safing", "L",
        "Only the safety-limit edit, not arbitrary EPS value changes, is selected for this branch.",
        "Writable EPS safety-limit function")
    add("HELPER", "Power Fault Changes Mode", "safeModeInduced(Sat)",
        "powerSafetyLimitChanged(Sat, Power), initialMode(Sat, operational), flow(StatusFlow, Power, Fdir), carries(StatusFlow, status_event), componentOf(Fdir, Sat), func(Fdir, power_fault_safing)",
        "repeated safing", "L",
        "The same spacecraft routes EPS status into a power fault response that can enter safe mode.",
        "EPS status flow and power fault response", evidence_tech="EX-0012.09")

    # Safe mode may be the result of an earlier technique in the same graph,
    # rather than only the satellite's selected initial mode.
    add("REC-0007", "Observe Induced Safe Mode", "knowledge(Sat, safe_mode_indicators)",
        "safeModeInduced(Sat), observedDownlink(Sat, Downlink), carries(Downlink, status_event)",
        first_sentence("REC-0007"), "M",
        "The attacker sees a status downlink after an induced protective transition.",
        "Induced mode change and observed status downlink")
    add("IA-0010", "Enter Induced Safe Recovery", "initialAccess(Sat, safe_recovery)",
        "safeModeInduced(Sat), missionCommandSubmission(Sat, Uplink), componentOf(Unit, Sat), safeCallable(Unit, safe_recovery)",
        first_sentence("IA-0010"), "M",
        "A preceding mode-changing technique supplies Safe, followed by a command path to a recovery function.",
        "Induced Safe state and callable recovery command")
    add("EX-0011", "Abuse Induced Safe Recovery", "safeModeAbused(Sat)",
        "safeModeInduced(Sat), missionCommandSubmission(Sat, Uplink), componentOf(Unit, Sat), safeCallable(Unit, safe_recovery)",
        first_sentence("EX-0011"), "M",
        "The previously induced Safe state exposes the modeled recovery command branch.",
        "Induced Safe mode and recovery command")

    # A user segment can reach a spacecraft receiver only if the mission
    # service forwards that tasking onto the selected command uplink.
    add("EX-0013.01", "Flood Forwarded User Tasks", "flooding(Sat, Comms)",
        "initialAccess(Sat, user_segment), asset(UserAsset, user_segment), componentOf(UserService, UserAsset), groundPath(UserService,MissionService,Route), carries(Route, user_tasking), componentOf(MissionService, Station), groundRole(Station, Sat, Role), func(MissionService, user_task_forward), flow(Uplink, MissionService, Comms), flowKind(Uplink, uplink), carries(Uplink, command), componentOf(Comms, Sat), func(Comms, command_receive), link(MissionService, Comms, Uplink, rf_frame)",
        first_sentence("EX-0013.01"), "L",
        "The user request path is connected to a task-forwarding mission service and the same receiver. A service that does not forward tasks cannot satisfy this branch.",
        "User task flow, mission service and satellite command receiver")

    # A ground or supplier foothold does not itself reveal data. The selected
    # read-scoped path and matching store remain required.
    add("EXF-0009", "Copy Partner Data After Provider Access",
        "attackerDataCopy(Sat, Kind, Store)",
        "compromisedInfrastructureAvailable(Station), groundRole(Station, Sat, provider), componentOf(ProviderService, Station), groundFoothold(ProviderService, Sat), groundPath(ProviderService,Store,Route), componentOf(Store, Partner), asset(Partner, partner), serviceReadAccess(Store, Sat), stores(Store, Kind, Sat)",
        first_sentence("EXF-0009"), "L",
        "A reached provider service has a drawn route to the partner store, and the attacker separately has read scope to the exact item.",
        "Compromised provider service and read-scoped partner store")
    add("EXF-0008", "Copy Supplier Data After Vendor Access",
        "attackerDataCopy(Sat, Kind, Store)",
        "initialAccess(Sat, vendor), componentOf(Store, Supplier), asset(Supplier, supplier), serviceReadAccess(Store, Sat), stores(Store, Kind, Sat)",
        first_sentence("EXF-0008"), "L",
        "Vendor entry is combined with a separately established read scope for the matching supplier store.",
        "Vendor entry and supplier data store")

    # Vendor access can be an explicit co-prerequisite of a selected poisoned
    # package; the store still needs an authorized write route.
    add("IA-0001.02", "Poison Update Through Vendor",
        "supplyChainPoisoned(Sat, update_package)",
        "initialAccess(Sat, vendor), initialMode(Sat, pre_launch), serviceWriteAccess(Store, Sat), stores(Store, update_package, Sat)",
        first_sentence("IA-0001.02"), "M",
        "The same supplier-access path has write permission to the delivered update package.",
        "Vendor entry, update package store and write scope")
    add("IA-0001.01", "Poison Dependency Through Vendor",
        "supplyChainPoisoned(Sat, software_dependency)",
        "initialAccess(Sat, vendor), initialMode(Sat, pre_launch), serviceWriteAccess(Store, Sat), stores(Store, software_dependency, Sat), componentOf(Store, Supplier), asset(Supplier, supplier)",
        first_sentence("IA-0001.01"), "M",
        "The vendor entry is tied to the same writable dependency store; it is not sufficient on its own.",
        "Vendor entry and writable software dependency")

    # The ground infrastructure and service-right branches keep acquisition,
    # access, and RF capture distinct.
    add("IA-0004.01", "Use Compromised Backup Station",
        "initialAccess(Sat, backup_ground)",
        "compromisedInfrastructureAvailable(Station), groundRole(Station, Sat, backup), componentOf(Commander, Station), groundCommandAccess(Commander, Sat), componentOf(GroundTx, Station), flow(Uplink, GroundTx, Comms), flowKind(Uplink, uplink), componentOf(Comms, Sat), link(GroundTx, Comms, Uplink, rf_frame)",
        first_sentence("IA-0004.01"), "M",
        "The compromised station is the selected backup for this satellite and also has command scope and RF contact.",
        "Compromised backup ground station and uplink")
    add("IA-0004.01", "Use Compromised Provider Backup",
        "initialAccess(Sat, backup_ground)",
        "compromisedInfrastructureAvailable(Station), groundRole(Station, Sat, provider), componentOf(Commander, Station), groundCommandAccess(Commander, Sat), componentOf(GroundTx, Station), flow(Uplink, GroundTx, Comms), flowKind(Uplink, uplink), componentOf(Comms, Sat), link(GroundTx, Comms, Uplink, rf_frame)",
        first_sentence("IA-0004.01"), "L",
        "The provider station must actually host command authority for this mission, in addition to being compromised.",
        "Compromised provider ground station and mission command uplink")
    add("IA-0004.01", "Use Leased Backup Station",
        "initialAccess(Sat, backup_ground)",
        "attackerControls(Right, service_right), serviceRightScope(Right, Station, command), groundRole(Station, Sat, backup), componentOf(GroundTx, Station), flow(Uplink, GroundTx, Comms), flowKind(Uplink, uplink), componentOf(Comms, Sat), link(GroundTx, Comms, Uplink, rf_frame)",
        first_sentence("IA-0004.01"), "L",
        "The lease must include command use for this mission and an actual backup-station uplink.",
        "Leased backup station and command-capable uplink")
    add("EXF-0003.01", "Capture Through Leased Ground Service",
        "capturedTraffic(Sat, Uplink, command)",
        "attackerControls(Right, service_right), serviceRightScope(Right, Station, monitor), componentOf(GroundTx, Station), groundRole(Station, Sat, Role), flow(Uplink, GroundTx, Comms), flowKind(Uplink, uplink), componentOf(Comms, Sat), carries(Uplink, command)",
        first_sentence("EXF-0003.01"), "L",
        "The service right includes monitoring of this station's uplink; a command-only lease does not imply interception.",
        "Leased station monitor scope and command uplink")
    add("EXF-0003.02", "Capture Through Leased Downlink",
        "capturedTraffic(Sat, Downlink, telemetry)",
        "attackerControls(Right, service_right), serviceRightScope(Right, Station, monitor), componentOf(GroundRx, Station), groundRole(Station, Sat, Role), flow(Downlink, Comms, GroundRx), flowKind(Downlink, downlink), componentOf(Comms, Sat), carries(Downlink, telemetry)",
        first_sentence("EXF-0003.02"), "L",
        "The lease includes telemetry monitoring at this specific station; command-only rights do not suffice.",
        "Leased station monitor scope and telemetry downlink")

    # C4: active RF reconnaissance and a targeted cyber capability can both
    # feed an RF spoof only where the drawn command flow lacks source checking.
    add("EX-0014", "Forge Surveyed RF Command Input", "spoofedInput(Sat, trusted)",
        "knowledge(Sat, active_rf_response), cyberCapability(Tool, exploit_tool), toolTargetRole(Tool, com), attackerControls(Tx, rf_transmitter), flow(Uplink, GroundTx, Comms), flowKind(Uplink, uplink), carries(Uplink, command), flowProtection(Uplink, source_auth, not_used), componentOf(Comms, Sat), link(Tx, Comms, Uplink, rf_frame)",
        first_sentence("EX-0014"), "L",
        "The active survey informs a com-targeted forged RF input, but only the selected unauthenticated command flow admits it. RF reconnaissance alone does not prove spoofing.",
        "Surveyed uplink, com-targeted tool and unauthenticated RF path")

    # C5 is a specific targeted update branch. Design knowledge is an AND
    # dependency here, while the general update-poisoning branch remains valid
    # without it. It must never be read as a universal prerequisite.
    add("IA-0001.02", "Poison Targeted Update From Vendor",
        "supplyChainPoisoned(Sat, update_package)",
        "knowledge(Sat, software_design), knowledge(Sat, data_bus_design), initialAccess(Sat, vendor), initialMode(Sat, pre_launch), serviceWriteAccess(Store, Sat), stores(Store, update_package, Sat)",
        first_sentence("IA-0001.02"), "L",
        "The C5 targeted package uses software and bus design knowledge together with vendor write access; other poisoning routes do not require both knowledge facts.",
        "Software design knowledge, bus design knowledge and writable vendor update")
    add("PER-0002.01", "Persist Poisoned Programmable Logic",
        "persistentAccess(Sat, hardware_backdoor)",
        "supplyChainPoisoned(Sat, update_package), stores(Store, update_package, Sat), groundPath(Store,GroundTx,Route), carries(Route, update_package), componentOf(Fpga, Sat), func(Fpga, programmable_logic_load), func(Fpga, persistent_bitstream), flow(UpdateFlow, GroundTx, Comms), carries(UpdateFlow, update_package), componentOf(Comms, Sat), link(GroundTx, Comms, UpdateFlow, rf_frame), flow(Bus, Comms, Fpga), carries(Bus, update_package)",
        "logic inserted in FPGA/ASIC designs", "L",
        "This is limited to an update package that actually loads persistent programmable logic; an ordinary software patch cannot become a hardware backdoor.",
        "Poisoned FPGA bitstream update and persistent logic load")
    add("PER-0002.01", "Identify Persistent Logic Backdoor Unit",
        "hardwareBackdoorAt(Sat, Fpga)",
        "supplyChainPoisoned(Sat, update_package), stores(Store, update_package, Sat), groundPath(Store,GroundTx,Route), carries(Route, update_package), componentOf(Fpga, Sat), func(Fpga, programmable_logic_load), func(Fpga, persistent_bitstream), flow(UpdateFlow, GroundTx, Comms), carries(UpdateFlow, update_package), componentOf(Comms, Sat), link(GroundTx, Comms, UpdateFlow, rf_frame), flow(Bus, Comms, Fpga), carries(Bus, update_package)",
        "logic inserted in FPGA/ASIC designs", "L",
        "The identified programmable-logic unit carries the persistent malicious bitstream.",
        "Specific persistent programmable-logic unit")
    add("EX-0010", "Load Code From Hardware Backdoor",
        "malwareInstalled(Sat)",
        "hardwareBackdoorAt(Sat, Fpga), componentOf(Loader, Sat), flow(Bus, Fpga, Loader), carries(Bus, software_update), func(Loader, software_package_load), attackerControls(Payload, exploit_tool), toolTargetRole(Payload, software_package)",
        first_sentence("EX-0010"), "L",
        "The persistent hardware entry reaches an actual software loader with an attacker-controlled package. The backdoor alone does not install code.",
        "Hardware backdoor, software update flow and loader")

    # C3: a hosted-payload route and a poisoned package are co-prerequisites
    # only for this selected parser-exploit branch. The later OS and bus steps
    # each require their own reachable target and exploit surface.
    add("EX-0009.01", "Exploit Flight Update From Hosted Payload",
        "codeExecution(Sat, flight_software)",
        "initialAccess(Sat, hosted_payload), supplyChainPoisoned(Sat, update_package), cyberCapability(Tool, exploit_tool), toolTargetRole(Tool, flight_software), componentOf(Payload, Sat), role(Payload, payload), flow(UpdateFlow, Payload, Flight), carries(UpdateFlow, update_package), componentOf(Flight, Sat), role(Flight, flight_software), func(Flight, software_package_load)",
        first_sentence("EX-0009.01"), "L",
        "The compromised hosted payload delivers the poisoned package to a flight-software loader and a matching exploit tool targets that parser. The package and foothold alone do not prove code execution.",
        "Hosted payload, poisoned package and flight-software update parser")
    add("EX-0009.02", "Escalate Flight Code Into Operating System",
        "codeExecution(Sat, operating_system)",
        "codeExecution(Sat, flight_software), cyberCapability(Tool, exploit_tool), toolTargetRole(Tool, operating_system), componentOf(Flight, Sat), role(Flight, flight_software), flow(Api, Flight, Os), carries(Api, software_update), componentOf(Os, Sat), role(Os, operating_system)",
        first_sentence("EX-0009.02"), "L",
        "An OS-targeted exploit and reachable flight-software to OS interface are additional requirements; flight-code execution alone does not grant OS control.",
        "Flight software to OS interface and OS exploit capability")
    add("LM-0002", "Pivot From Compromised Operating System",
        "lateralReach(Sat, Target)",
        "codeExecution(Sat, operating_system), componentOf(Os, Sat), role(Os, operating_system), flow(Bus, Os, Target), carries(Bus, bus_frame), flowProtection(Bus, bus_source_auth, not_used), componentOf(Target, Sat)",
        first_sentence("LM-0002"), "L",
        "OS control reaches only a target on its actual bus flow when bus source authentication is absent.",
        "Compromised operating system and unauthenticated bus path")

    # The following branches tie a changed or reached component to the same
    # flow that the next technique consumes. A generic satellite-level state
    # alone would not preserve that connection.
    add("IMP-0010", "Bias Local Awareness Sensor Data", "impact(Sat, 'IMP-0010')",
        "physicalConcealment(Sat, onboard_sda), componentOf(Sensor, Sat), role(Sensor, space_awareness_sensor), flow(Data, Sensor, Consumer), carries(Data, sensor_data)",
        first_sentence("IMP-0010"), "M",
        "The DE result concerns a local sensor whose values flow to another spacecraft component.",
        "Onboard awareness sensor and sensor-data flow")
    add("EXF-0010", "Route Host Bus Data Through Payload",
        "exfilPath(Sat, payload_auxiliary)",
        "initialAccess(Sat, hosted_payload), componentOf(Host, Sat), role(Host, cdh), componentOf(Payload, Sat), role(Payload, payload), flow(Bus, Host, Payload), carries(Bus, bus_frame), func(Payload, bus_data_export), flow(Downlink, Payload, GroundRx), flowKind(Downlink, downlink), carries(Downlink, bus_frame), attackerControls(Receiver, rf_receiver), link(Payload, Receiver, Downlink, rf_frame)",
        "route host-bus data into these channels", "L",
        "The compromised payload has a drawn host-bus input and a separate receivable downlink; passive payload capture alone would not alter a flow.",
        "Hosted payload bus intake and auxiliary downlink")
    add("IMP-0011", "Redirect Bus Data To Auxiliary Downlink",
        "impact(Sat, 'IMP-0011')", "exfilPath(Sat, payload_auxiliary)",
        first_sentence("IMP-0011"), "M",
        "Bus data is redirected to a payload auxiliary channel, changing its effective data flow.",
        "Payload auxiliary exfiltration route")
    add("EXF-0009", "Copy Partner Data After Partner Entry",
        "attackerDataCopy(Sat, Kind, Store)",
        "initialAccess(Sat, collaborator), componentOf(PartnerService, Partner), asset(Partner, partner), groundPath(PartnerService,Store,Route), componentOf(Store, Partner), serviceReadAccess(Store, Sat), stores(Store, Kind, Sat)",
        first_sentence("EXF-0009"), "L",
        "The collaborator entry reaches the same partner store and has a separately established read scope.",
        "Partner service entry and read-scoped data store")
    add("IA-0007.02", "Command Through Entered Backup Station",
        "missionCommandSubmission(Sat, Uplink)",
        "initialAccess(Sat, backup_ground), groundCommandAccess(Commander, Sat), componentOf(Commander, Station), groundRole(Station, Sat, backup), groundPath(Commander,GroundTx,Route), carries(Route, command), componentOf(GroundTx, Station), flow(Uplink, GroundTx, Comms), flowKind(Uplink, uplink), carries(Uplink, command), componentOf(Comms, Sat), link(GroundTx, Comms, Uplink, rf_frame)",
        first_sentence("IA-0007.02"), "M",
        "The backup-ground entry is usable for command injection only when it has command scope on that station and a matching uplink.",
        "Backup station entry, scoped command service and uplink")
    add("IA-0004.02", "Use Rogue Ground Against Backup Receiver",
        "initialAccess(Sat, backup_receiver)",
        "initialAccess(Sat, rogue_ground), attackerControls(Tx, rf_transmitter), flow(Uplink, GroundTx, Receiver), flowKind(Uplink, uplink), componentOf(Receiver, Sat), func(Receiver, backup_receive), link(Tx, Receiver, Uplink, rf_frame)",
        first_sentence("IA-0004.02"), "M",
        "The rogue station has RF contact with an actual backup receiving function, rather than an arbitrary spacecraft receiver.",
        "Rogue transmitter and spacecraft backup receiver")
    for technique, relation, kind in (
        ("RD-0002.01", "mission", "uplink"),
        ("RD-0002.02", "provider", "uplink"),
        ("RD-0002.01", "mission", "downlink"),
        ("RD-0002.02", "provider", "downlink"),
    ):
        if kind == "uplink":
            target, head = "EXF-0003.01", "capturedTraffic(Sat, Traffic, command)"
            traffic = "flow(Traffic, GroundTx, Comms), flowKind(Traffic, uplink), carries(Traffic, command), componentOf(GroundTx, Station), componentOf(Comms, Sat)"
        else:
            target, head = "EXF-0003.02", "capturedTraffic(Sat, Traffic, telemetry)"
            traffic = "flow(Traffic, Comms, GroundRx), flowKind(Traffic, downlink), carries(Traffic, telemetry), componentOf(GroundRx, Station), componentOf(Comms, Sat)"
        station_role = "Role" if relation == "mission" else "provider"
        add(target, "Capture Through Compromised Ground Monitor", head,
            f"compromisedInfrastructureAvailable(Station), groundRole(Station, Sat, {station_role}), componentOf(Monitor, Station), groundFoothold(Monitor, Sat), func(Monitor, baseband_monitor), {traffic}",
            first_sentence(target), "L",
            "The compromised station actually hosts a baseband monitor on the selected traffic direction; station compromise alone does not capture frames.",
            f"Compromised {relation} station and monitored {kind} flow")
    add("IA-0007.01", "Update Through Ground Foothold",
        "initialAccess(Sat, on_orbit_update)",
        "groundFoothold(Store, Sat), groundWriteAccess(Store, Sat), stores(Store, update_package, Sat), groundPath(Store,GroundTx,Route), carries(Route, update_package), flow(PackageFlow, GroundTx, Comms), carries(PackageFlow, update_package), componentOf(Comms, Sat), link(GroundTx, Comms, PackageFlow, rf_frame), componentOf(Loader, Sat), func(Loader, software_update), flow(Bus, Comms, Loader), carries(Bus, update_package)",
        first_sentence("IA-0007.01"), "M",
        "The foothold must include write scope at the actual update store and a complete delivery route to the onboard loader.",
        "Ground foothold, writable update store and onboard loader")
    add("IA-0007.02", "Command Through Ground Foothold",
        "missionCommandSubmission(Sat, Uplink)",
        "groundFoothold(Commander, Sat), groundCommandAccess(Commander, Sat), componentOf(Commander, Station), groundRole(Station, Sat, Role), groundPath(Commander,GroundTx,Route), carries(Route, command), componentOf(GroundTx, Station), flow(Uplink, GroundTx, Comms), flowKind(Uplink, uplink), carries(Uplink, command), componentOf(Comms, Sat), link(GroundTx, Comms, Uplink, rf_frame)",
        first_sentence("IA-0007.02"), "M",
        "A ground foothold enables command submission only with command scope and the drawn station uplink.",
        "Ground foothold, command permission and uplink")
    add("IA-0002", "Access SDR Through Update Route",
        "initialAccess(Sat, software_defined_radio)",
        "initialAccess(Sat, on_orbit_update), componentOf(Radio, Sat), role(Radio, com), func(Radio, software_defined_radio), func(Radio, software_update), componentOf(Comms, Sat), flow(Bus, Comms, Radio), carries(Bus, update_package)",
        first_sentence("IA-0002"), "L",
        "The on-orbit update path must reach the same reconfigurable radio; a generic update does not grant SDR access.",
        "Onboard update route to SDR")
    add("EXF-0006.01", "Retune Reached Software Defined Radio",
        "exfilPath(Sat, sdr)",
        "initialAccess(Sat, software_defined_radio), missionCommandSubmission(Sat, Uplink), componentOf(Radio, Sat), func(Radio, software_defined_radio), func(Radio, configuration_write), flow(Downlink, Radio, GroundRx), flowKind(Downlink, downlink), observedDownlink(Sat, Downlink)",
        first_sentence("EXF-0006.01"), "L",
        "The reached SDR also needs a configuration command route and an observed output downlink.",
        "Reached SDR, command path and downlink")
    add("PER-0002", "Retain Backdoor Through Update",
        "persistentAccess(Sat, backdoor)",
        "initialAccess(Sat, on_orbit_update), componentOf(Loader, Sat), func(Loader, software_package_load), func(Loader, persistent_software_load), softwareLoadReach(Sat, Loader), attackerControls(Payload, exploit_tool), toolTargetRole(Payload, software_package)",
        first_sentence("PER-0002"), "L",
        "The update reaches a loader that retains an altered package across reboot; a temporary update path is insufficient.",
        "On-orbit update and persistent software loader")
    add("EX-0003", "Patch Authentication Through Update",
        "securityControlChanged(Sat, authentication)",
        "initialAccess(Sat, on_orbit_update), componentOf(Auth, Sat), role(Auth, authentication), func(Auth, software_update), softwareLoadReach(Sat, Auth)",
        first_sentence("EX-0003"), "L",
        "The update route must reach the authentication implementation and change it, not merely reach any software loader.",
        "On-orbit update route to authentication software")
    add("EX-0013", "Flood From Rogue Ground Station", "invalidInputLoad(Sat, Comms)",
        "initialAccess(Sat, rogue_ground), attackerControls(Tx, rf_transmitter), flow(Uplink, GroundTx, Comms), flowKind(Uplink, uplink), componentOf(Comms, Sat), link(Tx, Comms, Uplink, rf_frame)",
        first_sentence("EX-0013"), "M",
        "A mission-compatible rogue transmitter with RF reach can flood the receiver; command acceptance is not required for this RF-load branch.",
        "Rogue ground transmitter and reachable spacecraft receiver")

    add("EX-0009.03", "Exploit Known Cots Weakness",
        "codeExecution(Sat, cots_foss)",
        "knowledge(Sat, known_weaknesses), cyberCapability(Tool, exploit_tool), toolTargetRole(Tool, cots_foss), componentOf(Unit, Sat), role(Unit, cots_foss), flow(Input, Source, Unit), carries(Input, command), initialAccess(Sat, rogue_entity)",
        first_sentence("EX-0009.03"), "L",
        "Knowledge of a relevant weakness is combined with a role-matched exploit and a command input path; knowing it alone does not execute code.",
        "Known weakness, COTS exploit and target input flow")
    add("IA-0011", "Reach Auxiliary Debug From ATLO",
        "initialAccess(Sat, auxiliary_device)",
        "initialAccess(Sat, atlo), componentOf(Unit, Sat), hasInterface(Unit, test_debug), attackerControls(Resource, maintenance_tool), physicalOpportunity(Resource, Unit, test_access)",
        first_sentence("IA-0011"), "L",
        "The same ATLO-accessible unit exposes the auxiliary debug interface and remains physically reachable.",
        "ATLO access and auxiliary debug interface")
    add("EX-0010.05", "Inject Process From Auxiliary Device",
        "maliciousCodeEffect(Sat, process_injection)",
        "initialAccess(Sat, auxiliary_device), componentOf(Aux, Sat), hasInterface(Aux, test_debug), flow(Load, Aux, Process), carries(Load, software_update), componentOf(Process, Sat), role(Process, telemetry_handler), attackerControls(Payload, exploit_tool), toolTargetRole(Payload, software_package)",
        first_sentence("EX-0010.05"), "L",
        "The auxiliary device has a drawn software-load route into the telemetry process and an attacker-controlled payload.",
        "Auxiliary debug device and telemetry process load flow")
    add("EX-0012.06", "Alter Payload Data From Auxiliary Device",
        "onboardValueChanged(Sat, payload_data)",
        "initialAccess(Sat, auxiliary_device), componentOf(Aux, Sat), flow(Data, Aux, Payload), carries(Data, payload_science), componentOf(Payload, Sat), role(Payload, payload), func(Payload, configuration_write)",
        first_sentence("EX-0012.06"), "L",
        "The reached auxiliary device has a writable data route into the same payload.",
        "Auxiliary device and writable payload-data flow")
    add("EX-0004", "Alter Boot Image Through Grapple Access",
        "codeAltered(Sat, boot_chain)",
        "initialAccess(Sat, grappling), componentOf(Boot, Sat), hasInterface(Boot, test_debug), attackerControls(Tool, maintenance_tool), physicalOpportunity(Tool, Boot, test_access), func(Boot, boot_image_load)",
        first_sentence("EX-0004"), "L",
        "Grappling must expose the boot debug interface and allow maintenance-tool access; proximity alone cannot rewrite boot code.",
        "Grapple proximity, boot debug interface and maintenance tool")
    add("EX-0012.06", "Alter Payload Data From Host Access",
        "onboardValueChanged(Sat, payload_data)",
        "initialAccess(Sat, host_spacecraft), componentOf(Host, Sat), role(Host, cdh), flow(Bus, Host, Payload), carries(Bus, payload_science), componentOf(Payload, Sat), role(Payload, payload), func(Payload, configuration_write)",
        first_sentence("EX-0012.06"), "L",
        "Host-spacecraft access is tied to a writable payload data path in the same spacecraft.",
        "Reached host C and DH and payload data path")
    add("IA-0007", "Pivot From User Service To Mission Ground",
        "groundFoothold(Service, Sat)",
        "initialAccess(Sat, user_segment), asset(UserAsset, user_segment), componentOf(UserService, UserAsset), entryPoint(UserService), groundPath(UserService,Service,Route), attackerControls(Cred, credential), credentialScope(Cred, Service, login), componentOf(Service, Station), groundRole(Station, Sat, Role)",
        first_sentence("IA-0007"), "L",
        "A user-segment entry can pivot only through a reachable mission service with a valid login credential for that service.",
        "User-segment entry and mission ground login")
    add("EXF-0002.01", "Observe Supply From Hosted Payload",
        "sideChannelData(Sat, power)",
        "initialAccess(Sat, hosted_payload), componentOf(Payload, Sat), role(Payload, payload), componentOf(Power, Sat), flow(Supply, Power, Payload), carries(Supply, power_state), func(Payload, local_power_monitor)",
        first_sentence("EXF-0002.01"), "L",
        "The hosted payload must actually monitor its local supply path; hosted placement alone does not reveal power traces.",
        "Hosted payload and monitored local supply flow")
    add("IA-0010", "Time Recovery Access From Indicators",
        "initialAccess(Sat, safe_recovery)",
        "safeModeInduced(Sat), knowledge(Sat, safe_mode_indicators), missionCommandSubmission(Sat, Uplink), componentOf(Unit, Sat), safeCallable(Unit, safe_recovery)",
        first_sentence("IA-0010"), "L",
        "Observed Safe indicators help time an already reachable recovery command; the observation alone grants no access.",
        "Observed Safe status and recovery command route")
    add("EX-0011", "Abuse Entered Safe Recovery",
        "safeModeAbused(Sat)",
        "initialAccess(Sat, safe_recovery), missionCommandSubmission(Sat, Uplink), componentOf(Unit, Sat), safeCallable(Unit, safe_recovery)",
        first_sentence("EX-0011"), "L",
        "The attacker uses a recovery function that remains callable on the reached command path.",
        "Entered safe recovery and callable function")
    add("EX-0012.07", "Edit Propulsion In Safe Recovery",
        "onboardValueChanged(Sat, propulsion)",
        "safeModeAbused(Sat), missionCommandSubmission(Sat, Uplink), writableUnit(Sat, Propulsion), role(Propulsion, propulsion), safeCallable(Propulsion, propulsion_parameter_edit)",
        first_sentence("EX-0012.07"), "L",
        "The propulsion edit is allowed on the Safe recovery command path and reaches the same writable propulsion unit.",
        "Safe recovery and writable propulsion parameter function")
    add("EX-0010", "Load Payload In Safe Recovery",
        "malwareInstalled(Sat)",
        "safeModeAbused(Sat), missionCommandSubmission(Sat, Uplink), componentOf(Loader, Sat), safeCallable(Loader, software_package_load), softwareLoadReach(Sat, Loader), attackerControls(Payload, exploit_tool), toolTargetRole(Payload, software_package)",
        first_sentence("EX-0010"), "L",
        "The Safe recovery path must permit package loading and reach the same loader with a controlled package.",
        "Safe recovery loader and malicious package")
    add("IA-0006", "Command Hosted Payload Through Partner",
        "initialAccess(Sat, hosted_payload)",
        "initialAccess(Sat, collaborator), groundCommandAccess(Commander, Sat), groundPath(Commander,GroundTx,Route), carries(Route, command), componentOf(Comms, Sat), componentOf(Payload, Sat), role(Payload, payload), flow(Uplink, GroundTx, Comms), carries(Uplink, command), link(GroundTx, Comms, Uplink, rf_frame), flow(Bus, Comms, Payload), carries(Bus, command)",
        first_sentence("IA-0006"), "L",
        "The collaborator entry includes command authority and a complete command route to the hosted payload.",
        "Partner ground command path and hosted payload")
    add("LM-0003", "Pivot From Rogue Crosslink Neighbor",
        "lateralReach(TargetSat, TargetComms)",
        "initialAccess(TargetSat, rogue_spacecraft), flow(Crosslink, NeighborComms, TargetComms), flowKind(Crosslink, crosslink), componentOf(TargetComms, TargetSat), flowProtection(Crosslink, source_auth, not_used)",
        first_sentence("LM-0003"), "L",
        "The rogue neighbor has a drawn unauthenticated crosslink to the target communications unit.",
        "Rogue crosslink neighbor and target communications interface")
    add("IA-0001.03", "Alter Hardware Through Vendor Entry",
        "supplyChainPoisoned(Sat, hardware)",
        "initialAccess(Sat, vendor), initialMode(Sat, pre_launch), componentOf(Unit, Sat), hasInterface(Unit, test_debug), attackerControls(Tool, maintenance_tool), physicalOpportunity(Tool, Unit, test_access)",
        first_sentence("IA-0001.03"), "L",
        "The vendor route still needs actual prelaunch physical or debug access to the target hardware.",
        "Vendor entry and prelaunch hardware test access")
    add("DE-0001", "Suppress Fault Management From Injected Process",
        "evasionEffect(Sat, fault_management)",
        "maliciousCodeEffect(Sat, process_injection), componentOf(Process, Sat), role(Process, telemetry_handler), flow(Status, Process, Fdir), carries(Status, status_event), componentOf(Fdir, Sat), func(Fdir, watchdog_fdir)",
        first_sentence("DE-0001"), "L",
        "The injected telemetry process feeds the spacecraft fault-management function; injection elsewhere cannot suppress it.",
        "Injected telemetry process and FDIR status path")

    # A replayed bus command may use a native target action; a replayed RF
    # command can induce safing only when its selected flow carries that action.
    add("IMP-0007", "Repeat Native Bus Action",
        "impact(Sat, 'IMP-0007')",
        "busReplay(Sat, Target), componentOf(Target, Sat), func(Target, native_actuation), flow(Bus, Source, Target), carries(Bus, bus_frame), flowProtection(Bus, bus_source_auth, not_used)",
        first_sentence("IMP-0007"), "L",
        "The replay reaches an unauthenticated bus target that executes a native actuator function.",
        "Replayed bus message and native actuator target")
    add("EX-0001.01", "Replay Safing Command", "safeModeInduced(Sat)",
        "replaySubmitted(Sat, Uplink), carries(Uplink, safing_command), flow(Uplink, GroundTx, Comms), componentOf(Comms, Sat), flow(Bus, Comms, Fdir), carries(Bus, command), componentOf(Fdir, Sat), func(Fdir, commanded_safing), initialMode(Sat, operational)",
        "initiating safing or recovery scripts", "L",
        "The selected replay is a safing command routed to an actual FDIR command function. Counter and timing acceptance remain scenario dependent.",
        "Safing-command uplink and FDIR command path")

    add("EX-0012.03", "Write Onboard Configuration Record",
        "onboardValueChanged(Sat, configuration_record)",
        "writableUnit(Sat, Store), role(Store, file_system), stores(Store, configuration_record, Sat)",
        "alter limit and configuration records", "M",
        "The same writable memory store holds an authoritative configuration record.",
        "Writable onboard configuration store")
    add("IMP-0009", "Change Memory Configuration Record", "impact(Sat, 'IMP-0009')",
        "onboardValueChanged(Sat, configuration_record)",
        first_sentence("IMP-0009"), "H",
        "The changed object is explicitly an onboard configuration record.",
        "Modified configuration record")
    add("EX-0012.03", "Write Onboard Mission Data",
        "onboardValueChanged(Sat, payload_data)",
        "writableUnit(Sat, Store), role(Store, file_system), stores(Store, payload_science, Sat)",
        "place chosen bytes at chosen addresses", "L",
        "The writable memory target is specifically the payload data store.",
        "Writable onboard payload-data store")
    add("EX-0012.03", "Overwrite Executable Image",
        "codeAltered(Sat, flight_software)",
        "writableUnit(Sat, Store), role(Store, file_system), stores(Store, executable_image, Sat), componentOf(Loader, Sat), func(Loader, software_package_load), flow(ImageFlow, Store, Loader), carries(ImageFlow, executable_image)",
        "overwrite portions of executable images", "L",
        "The selected memory write alters an executable image loaded by a spacecraft software loader.",
        "Writable executable-image store and loader flow")

    add("EX-0012.02", "Disrupt Command Route Table",
        "commandFlowDisrupted(Sat)",
        "writableUnit(Sat, Cdh), role(Cdh, cdh), func(Cdh, command_route_update), flow(CommandFlow, Cdh, Target), carries(CommandFlow, command), componentOf(Target, Sat)",
        "commands can be misdelivered, dropped, duplicated", "L",
        "The changed routing entry affects a drawn command flow leaving this C and DH unit.",
        "Writable C and DH routing table and command flow")
    add("DE-0003.03", "Disable Command Receiver",
        "commandFlowDisrupted(Sat)",
        "writableUnit(Sat, Radio), role(Radio, com), func(Radio, receiver_enable_control), flow(Uplink, GroundTx, Radio), flowKind(Uplink, uplink), carries(Uplink, command)",
        "outside intervention cannot arrive", "L",
        "The selected receiver-enable edit disables a receiver on the actual command uplink.",
        "Writable command receiver and uplink")
    add("DE-0003.06", "Suppress Downlink Mode",
        "telemetryHidden(Sat, any)",
        "writableUnit(Sat, Radio), role(Radio, com), func(Radio, telemetry_mode), flow(Downlink, Radio, GroundRx), flowKind(Downlink, downlink), carries(Downlink, telemetry)",
        "thin, defer, or reroute observability", "L",
        "The selected downlink-mode edit suppresses an actual telemetry flow.",
        "Writable telemetry radio and downlink")
    add("EX-0012.10", "Disrupt Command Dispatch",
        "commandFlowDisrupted(Sat)",
        "writableUnit(Sat, Cdh), role(Cdh, cdh), func(Cdh, command_dispatch_update), flow(CommandFlow, Cdh, Target), carries(CommandFlow, command), componentOf(Target, Sat)",
        "how commands are parsed, queued, and dispatched", "L",
        "The selected C and DH dispatch edit affects a drawn downstream command path.",
        "Writable command dispatcher and routed command flow")
    add("IMP-0011", "Change Command Flow After Dispatch Edit",
        "impact(Sat, 'IMP-0011')", "commandFlowDisrupted(Sat)",
        first_sentence("IMP-0011"), "M",
        "A command flow is misrouted or withheld by the selected routing or dispatch edit.",
        "Disrupted internal command flow")

    add("EX-0003", "Patch Flight Authentication Binary",
        "codeAltered(Sat, flight_software)",
        "writableUnit(Sat, Auth), role(Auth, authentication), func(Auth, flight_binary_patch)",
        "patching flight binaries", "L",
        "The selected authentication change is a flight-binary patch, not only a configuration value edit.",
        "Writable flight authentication binary")
    add("IA-0002", "Load Reconfigured Radio Bitstream",
        "codeAltered(Sat, programmable_logic)",
        "initialAccess(Sat, software_defined_radio), componentOf(Radio, Sat), role(Radio, com), func(Radio, programmable_logic_load)",
        "loading of bitstreams", "L",
        "The reached SDR has a bitstream-load function and the selected access branch changes that implementation.",
        "Reconfigurable radio and bitstream-load function")
    add("PER-0001", "Retain Altered Boot Implementation",
        "codeAltered(Sat, boot_chain)",
        "persistentAccess(Sat, memory), componentOf(Boot, Sat), func(Boot, boot_image_load), componentOf(Store, Sat), stores(Store, boot_image, Sat)",
        "unauthorized logic is reinstated", "L",
        "The persistent unauthorized memory path is the boot image loaded by this spacecraft.",
        "Persistent boot-image store and boot loader")
    add("IMP-0012", "Retain Software Backdoor Implementation",
        "impact(Sat, 'IMP-0012')",
        "persistentAccess(Sat, backdoor), persistentAccess(Sat, software_backdoor)",
        first_sentence("IMP-0012"), "M",
        "The parent persistence result is restricted to its software-backdoor branch.",
        "Persisted software backdoor")
    add("EXF-0006.01", "Replace SDR Processing Chain",
        "codeAltered(Sat, programmable_logic)",
        "initialAccess(Sat, software_defined_radio), componentOf(Radio, Sat), role(Radio, com), func(Radio, dsp_chain_load), exfilPath(Sat, sdr)",
        "modifying DSP chains", "L",
        "The reached SDR uses a writable DSP chain, rather than only a tunable output profile.",
        "SDR DSP-chain load function")

    add("EX-0001.02", "Repeat Bus Replay At High Rate",
        "busReplayBurst(Sat, Target)",
        "busReplay(Sat, Target), componentOf(Target, Sat), func(Target, finite_bus_queue)",
        "consume bandwidth", "L",
        "The controlled replay source can repeat the captured bus frame against a target with a finite queue.",
        "Repeated bus replay and finite target queue")
    add("IMP-0013", "Exhaust Bus Queue Through Replay",
        "impact(Sat, 'IMP-0013')", "busReplayBurst(Sat, Target)",
        first_sentence("IMP-0013"), "L",
        "A high-rate replay against a finite bus queue can monopolize its processing capacity.",
        "Bus replay burst and finite queue")
    add("EX-0001.01", "Repeat Captured Command At High Rate",
        "replayCommandBurst(Sat, Uplink)",
        "replaySubmitted(Sat, Uplink), flow(Uplink, GroundTx, Comms), componentOf(Comms, Sat), func(Comms, finite_command_queue)",
        "congest command queues", "L",
        "A captured command can be sent repeatedly to this finite receiver queue; this result is distinct from one replay submission.",
        "Repeated replay on a finite command uplink")
    add("IMP-0013", "Congest Receiver With Replayed Commands",
        "impact(Sat, 'IMP-0013')", "replayCommandBurst(Sat, Uplink)",
        first_sentence("IMP-0013"), "L",
        "Repeated submissions of the captured command can congest a finite command queue; one replay alone is insufficient.",
        "Replayable uplink and finite receiver queue")
    add("EX-0012.04", "Expand Subscriber Fanout",
        "resourceLoad(Sat, subscriber_fanout)",
        "writableUnit(Sat, Cdh), role(Cdh, cdh), func(Cdh, high_fanout_subscribers)",
        "consume bandwidth and CPU", "L",
        "This selected subscriber-table edit expands routing fanout and consumes processing resources.",
        "Writable C and DH subscriber fanout")
    add("EX-0012.05", "Force Rapid Schedule Recompute",
        "resourceLoad(Sat, schedule_recompute)",
        "writableUnit(Sat, Cdh), role(Cdh, cdh), func(Cdh, rapid_schedule_recompute)",
        "monopolize cores", "L",
        "The chosen scheduling edit repeatedly invokes an expensive onboard scheduler.",
        "Writable onboard scheduler with rapid recompute")
    for load_kind in ("subscriber_fanout", "schedule_recompute"):
        add("IMP-0013", "Consume Onboard Processing Capacity",
            "impact(Sat, 'IMP-0013')", f"resourceLoad(Sat, {load_kind})",
            first_sentence("IMP-0013"), "L",
            f"The {load_kind} branch produces sustained onboard processing load.",
            f"Onboard resource load from {load_kind}")

    add("IMP-0009", "Change Fault Management Parameters",
        "impact(Sat, 'IMP-0009')",
        "evasionEffect(Sat, fault_management), onboardValueChanged(Sat, watchdog)",
        first_sentence("IMP-0009"), "M",
        "The DE fault-management route has actually changed watchdog configuration, not only its reporting.",
        "Changed watchdog parameter")
    add("IMP-0012", "Patch Fault Management Implementation",
        "impact(Sat, 'IMP-0012')",
        "evasionEffect(Sat, fault_management), codeAltered(Sat, flight_software)",
        first_sentence("IMP-0012"), "M",
        "The DE route changes flight code used by fault management.",
        "Altered flight fault-management code")
    add("DE-0001", "Mute Fault Publisher", "telemetryHidden(Sat, any)",
        "evasionEffect(Sat, fault_management), componentOf(Fdir, Sat), func(Fdir, fault_publisher_suppression), flow(Status, Fdir, Comms), carries(Status, status_event), componentOf(Comms, Sat)",
        "muting publishers that report faults", "L",
        "The attacked fault publisher feeds an actual spacecraft status flow to communications.",
        "FDIR event publisher and status flow")
    add("DE-0003.04", "Desensitize Command Receiver", "commandFlowDisrupted(Sat)",
        "evasionValueChanged(Sat, receiver_strength), componentOf(Radio, Sat), role(Radio, com), func(Radio, agc_receive_disable), flow(Uplink, GroundTx, Radio), flowKind(Uplink, uplink), carries(Uplink, command)",
        "prevent the spacecraft from receiving ground commands", "L",
        "The AGC edit is the selected desensitizing branch and applies to the actual uplink receiver.",
        "Desensitized command receiver and uplink")
    add("DE-0003.13", "Suppress Trusted Telemetry Handler", "telemetryHidden(Sat, any)",
        "evasionValueChanged(Sat, trusted_reporting), componentOf(Process, Sat), role(Process, telemetry_handler), func(Process, telemetry_suppression), flow(Status, Process, Comms), carries(Status, status_event), componentOf(Comms, Sat)",
        "suppress, delay, filter, or selectively conceal telemetry", "L",
        "The modified reporting process is selected to suppress a drawn status flow.",
        "Compromised telemetry handler and downlink publisher")

    # An EMP event must hit a specifically modeled data, configuration, or
    # programmable-logic unit before any typed IMP can follow.
    for role, result, label, mapping in (
        ("register_bank", "onboardValueChanged(Sat, register)", "Upset Configuration Register", "Configuration register bank"),
        ("file_system", "onboardValueChanged(Sat, payload_data)", "Upset Stored Mission Data", "Onboard mission data store"),
        ("programmable_logic", "codeAltered(Sat, programmable_logic)", "Upset Programmable Logic", "Programmable logic unit"),
    ):
        extra = ", stores(Unit, payload_science, Sat)" if role == "file_system" else ""
        add("EX-0007", label, result,
            f"attackerControls(Source, emp_asset), componentOf(Unit, Sat), role(Unit, {role}), physicalOpportunity(Source, Unit, emp_exposure){extra}",
            first_sentence("EX-0007"), "L",
            "The EMP opportunity reaches this specific typed target; a generic upset does not establish which state changed.",
            mapping)
    add("EX-0012.01", "Write Sensor Data Register",
        "spoofedInput(Sat, sensor_data)",
        "writableUnit(Sat, Register), role(Register, register_bank), func(Register, sensor_data_register)",
        "modify specific values", "L",
        "The selected register stores a sensor value consumed as data, not just a configuration bit.",
        "Writable sensor-value register")
    add("EX-0005.02", "Select Hardware Boot Mode",
        "hardwareEffect(Sat, boot_mode)",
        "writableUnit(Sat, Unit), func(Unit, maintenance_command), func(Unit, boot_mode_select)",
        "boot-mode or fuse-programming sequences", "L",
        "The selected hardware command changes the boot mode of this spacecraft.",
        "Writable hardware boot-mode selector")
    add("IMP-0008", "Change Hardware Boot Mode",
        "impact(Sat, 'IMP-0008')", "hardwareEffect(Sat, boot_mode)",
        first_sentence("IMP-0008"), "M",
        "Boot mode is an actual operational mode after the hardware command.",
        "Changed boot mode")
    add("EX-0005.02", "Change Hardware Calibration",
        "onboardValueChanged(Sat, calibration)",
        "writableUnit(Sat, Unit), func(Unit, maintenance_command), func(Unit, persistent_calibration)",
        "altering persistent calibration", "L",
        "This maintenance command alters persistent calibration, rather than another hardware setting.",
        "Writable persistent calibration")
    add("IMP-0009", "Change Persistent Calibration",
        "impact(Sat, 'IMP-0009')", "onboardValueChanged(Sat, calibration)",
        first_sentence("IMP-0009"), "M",
        "Persistent calibration is an onboard configuration setting.",
        "Changed calibration")
    add("EX-0005.02", "Switch Hardware Timing Source",
        "onboardValueChanged(Sat, clock)",
        "writableUnit(Sat, Clock), role(Clock, clock), func(Clock, maintenance_command), func(Clock, timing_source_select)",
        "switching timing sources", "L",
        "The maintenance command changes the selected spacecraft clock source.",
        "Writable onboard timing source")

    # RD asset classes are OR branches. A jammer is never silently treated as
    # a PNT spoofer, a laser as an EMP source, or a generic kinetic weapon as a
    # co-orbital vehicle. The selected procurement class must match the target.
    add("RD-0005.04", "Acquire Pnt Spoofing Asset",
        "attackerControls(Resource, pnt_spoofer)",
        "procurementOption(Resource, Provider, pnt_spoofer)",
        "spoofing crafts believable but false signals", "M",
        "A separately selected PNT spoofing resource supplies this electronic-ASAT branch; jammer acquisition does not.",
        "Attacker PNT spoofer acquisition option")
    add("RD-0005.02", "Acquire Electromagnetic Pulse Asset",
        "attackerControls(Resource, emp_asset)",
        "procurementOption(Resource, Provider, emp_asset)",
        "some concepts aim to generate broader electromagnetic effects", "L",
        "Only an explicitly EMP-capable non-kinetic resource supplies the EMP technique, not every laser or high-power microwave asset.",
        "Attacker EMP-capable resource acquisition option")
    add("EX-0007", "Induce Upset After Emp Exposure",
        "hardwareEffect(Sat, single_event_upset)",
        "physicalEffectOn(Sat, Unit, emp_exposure), componentOf(Unit, Sat), func(Unit, seu_sensitive)",
        "intense electromagnetic stimuli", "L",
        "An EMP exposure may induce an SEU only in a modeled susceptible component.",
        "EMP-exposed SEU-sensitive spacecraft component")
    add("RD-0005.03", "Acquire Coorbital Kinetic Vehicle",
        "attackerControls(Resource, satellite)",
        "procurementOption(Resource, Provider, coorbital_satellite)",
        "co-orbital systems maneuver in space to approach and impact a target", "M",
        "A co-orbital spacecraft is a specific kinetic ASAT class; a direct-ascent weapon does not satisfy this branch.",
        "Attacker co-orbital satellite acquisition option")
    add("IA-0007.02", "Submit Command From Persistent Ground Session",
        "missionCommandSubmission(Sat, Uplink)",
        "persistentGroundAccess(Service, Sat), groundCommandAccess(Service, Sat), componentOf(Service, Station), groundRole(Station, Sat, Role), groundPath(Service,GroundTx,Route), carries(Route, command), componentOf(GroundTx, Station), flow(Uplink, GroundTx, Comms), flowKind(Uplink, uplink), carries(Uplink, command), componentOf(Comms, Sat), link(GroundTx, Comms, Uplink, rf_frame)",
        first_sentence("IA-0007.02"), "M",
        "Persistent presence can submit a later command only when the same service still has command scope and a live mission uplink.",
        "Persistent ground service with command scope and uplink")

    # A copied or inferred secret keeps the authentication-flow identity. The
    # broad attackerKeyMaterial/1 fact alone cannot authorize every service.
    recovery = [
        ("IA-0005.01", "emanations", "initialAccess(Sat, proximity_emanations), sideChannelObservable(Observer, Processor, em)",
         "they can be used to reconstruct authentication material"),
        ("EX-0015", "side_channel", "sideChannelData(Sat, em), sideChannelObservable(Observer, Processor, em)",
         "reveals protocol state or key material"),
        ("EXF-0002.02", "em", "sideChannelData(Sat, em), sideChannelObservable(Observer, Processor, em)",
         "an adversary can recover keys or reconstruct processed data"),
        ("EXF-0005", "proximity", "sideChannelData(Sat, proximity), sideChannelObservable(Observer, Processor, em)",
         "recover information (keys, tables, procedure execution, payload content)"),
    ]
    for source_tech, method, source_body, source_quote in recovery:
        add(source_tech, "Recover Authentication Key From " + method.replace("_", " ").title(),
            f"recoveredKey(Sat, AuthFlow, {method})",
            source_body + ", componentOf(Processor, Sat), authProcessorFor(Processor, AuthFlow)",
            source_quote, "L",
            "The source description permits recovery from this key-processing channel. It is a conditional attack result, not a guarantee that every observed emission contains a usable key.",
            "Observed authentication processor and its exact command flow")
        add("RD-0003.02", "Acquire Key From " + method.replace("_", " ").title(),
            "attackerKeyForFlow(Sat, AuthFlow)", f"recoveredKey(Sat, AuthFlow, {method})",
            first_sentence("RD-0003.02"), "L",
            "The recovered key is carried into resource acquisition with the authentication-flow identity intact.",
            "Recovered key and same authentication flow")
    add("RD-0003.02", "Classify Recovered Key Material", "attackerKeyMaterial(Sat)",
        "attackerKeyForFlow(Sat, AuthFlow)", first_sentence("RD-0003.02"), "M",
        "A flow-scoped recovered key is also cryptographic material about this satellite; the reverse implication is invalid.",
        "Acquired flow-scoped key")
    add("LM-0007", "Traverse Payload With Recovered Key", "lateralReach(Sat, Payload)",
        "uplinkContactWithKey(Sat, Uplink, Comms), "
        "onboardCommandDelivery(Sat, Comms, Gateway), role(Gateway, cdh), "
        "onboardCommandDelivery(Sat, Gateway, Payload), role(Payload, payload)",
        "Using operator or service accounts, maintenance logins, station certificates, or spacecraft-recognized crypto", "L",
        "The existing uplink conditions and modeled command delivery on both sides of the same C and DH gateway are required. Delivery may use a verified same-spacecraft relay route. Command acceptance remains conditional.",
        "Recovered uplink key, attacker transmitter, C and DH gateway, payload command flows")
    add("PER-0005", "Retain Recovered Command Key", "persistentAccess(Sat, credentialed_command)",
        "uplinkContactWithKey(Sat, Uplink, Comms)",
        "These credentials may include system service accounts, user accounts, maintenance access credentials, cryptographic keys", "L",
        "A recovered key and a recurring command route allow a credentialed persistence scenario while the key stays valid; rotation or revocation is not inferred from the DFD.",
        "Recovered uplink key and repeatable command route")

    # A downlink echo is replay material only when the modeled data kind is a
    # complete, previously accepted command PDU tied to the same uplink.
    add("HELPER", "Carry Data Along Direct Flow", "dataPath(From, To, Kind)",
        "flow(Flow, From, To), carries(Flow, Kind)", "", "H",
        "A drawn directed flow carries this exact data kind.", "Directed DFD flow")
    add("HELPER", "Carry Data Along Routed Flow", "dataPath(From, To, Kind)",
        "flow(Flow, From, Via), carries(Flow, Kind), dataPath(Via, To, Kind)", "", "H",
        "Every hop of the directed DFD path carries the same data kind.", "Multi hop DFD data path")
    add("EXF-0003.02", "Capture Full Command Echo", "capturedTraffic(Sat, Uplink, command)",
        "observedDownlink(Sat, Downlink), carries(Downlink, accepted_command_pdu), records(Store, Uplink, accepted_command_pdu), stores(Store, accepted_command_pdu, Sat), componentOf(Store, Sat), dataPath(Store, Comms, accepted_command_pdu), flow(Downlink, Comms, GroundRx), componentOf(Comms, Sat)",
        "Downlinked command echoes, event logs, and file catalogs can expose internal activities", "L",
        "The attacker receives the full accepted command PDU from an onboard recorder tied to the exact uplink; an ordinary command event echo does not satisfy this branch.",
        "Onboard command recorder, accepted PDU data path, observed downlink and uplink")

    # Package poisoning must bind to the affected modules, not only to a
    # satellite-wide flag. The two modules are checked as distinct below.
    add("IA-0001.02", "Poison Package At Source Store", "poisonedPackageStore(Sat, Store)",
        "initialMode(Sat, pre_launch), serviceWriteAccess(Store, Sat), stores(Store, update_package, Sat)",
        "altering source before build, swapping signed binaries at distribution edges, subverting update metadata", "M",
        "The result retains the writable source store so later module delivery is bound to this same poisoned package.",
        "Prelaunch writable update package store")
    add("IA-0001.02", "Deliver Poisoned Package To Module", "compromisedSoftwareModule(Sat, Module)",
        "poisonedPackageStore(Sat, Store), dataPath(Store, Module, update_package), componentOf(Module, Sat), role(Module, software_module), func(Module, software_package_load)",
        "the implant arrives pre-trusted and executes as part of routine operations", "L",
        "A poisoned package reaches and loads in this specific software module. Actual installation is a conditional attack result.",
        "Source store, package delivery path and target software module")
    add("EX-0010", "Run Poisoned Software Module", "malwareInstalled(Sat)",
        "compromisedSoftwareModule(Sat, Module)",
        "Delivery commonly piggybacks on legitimate pathways: software/firmware updates", "M",
        "An installed malicious module is executable logic on the same spacecraft.",
        "Installed compromised software module")
    add("DE-0012", "Coordinate Two Poisoned Modules", "evasionEffect(Sat, component_collusion)",
        "compromisedSoftwareModule(Sat, First), compromisedSoftwareModule(Sat, Second), flow(Bus, First, Second), carries(Bus, bus_frame), First \\= Second",
        "two or more compromised components operating in coordination", "L",
        "Two distinct compromised modules exchange a bus message. Their cooperative malicious behavior is a scenario branch, not an effect of a single poisoned package flag.",
        "Two separately loaded software modules and their shared bus")
    add("DE-0012", "Trigger Module Collusion At Geofence", "evasionEffect(Sat, component_collusion)",
        "timedExecution(Sat, geofence), compromisedSoftwareModule(Sat, First), compromisedSoftwareModule(Sat, Second), flow(Bus, First, Second), carries(Bus, bus_frame), First \\= Second",
        "one component acting as a trigger agent, waiting for specific mission or system conditions", "L",
        "An installed geofence trigger coordinates two distinct poisoned modules through their drawn bus path.",
        "Geofence trigger and two compromised software modules")
    for data_kind in ("payload_science", "telemetry"):
        add("EXF-0003.02", "Capture Colluding Module Downlink", f"capturedTraffic(Sat, Downlink, {data_kind})",
            f"evasionEffect(Sat, component_collusion), compromisedSoftwareModule(Sat, ActionModule), flow(Feed, ActionModule, Comms), carries(Feed, {data_kind}), componentOf(Comms, Sat), flow(Downlink, Comms, GroundRx), flowKind(Downlink, downlink), carries(Downlink, {data_kind}), observedDownlink(Sat, Downlink)",
            "The attacker records spacecraft-to-ground traffic", "L",
            "A compromised module sends this data kind on the same spacecraft downlink that the attacker can receive. Collusion alone does not cause exfiltration.",
            "Compromised module, data feed, spacecraft downlink and attacker receiver")

    # A design-flaw attempt alone is not an effect. This narrow L branch names
    # the bus function and the exact internal command flow it may reorder.
    add("EX-0005.01", "Reorder Internal Bus Commands", "busSequenceAltered(Sat, Bus)",
        "hardwareFlawAttempt(Sat, Controller), func(Controller, bus_arbitration), flow(Bus, Controller, Target), flowKind(Bus, intra_segment), carries(Bus, command), componentOf(Target, Sat)",
        "bus arbitration or clock-domain crossing issues that permit stale or reordered writes", "L",
        "A reachable arbitration controller may cause stale or reordered writes on this exact command flow. The DFD does not establish that a real defect is present.",
        "Bus arbitration function, targeted debug access and internal command flow")
    add("IMP-0011", "Reorder Internal Command Flow", "impact(Sat, 'IMP-0011')",
        "busSequenceAltered(Sat, Bus)", "change its sequence", "L",
        "The conditional hardware branch changes the sequence of a drawn internal command flow, matching this impact mechanism.",
        "Changed internal command bus")
