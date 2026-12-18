"""Source-checked, executable clauses for the remaining active SPARTA techniques.

An evidence quote is the first complete sentence of the named official
description. The confidence field distinguishes a stated mechanism from a
conditional scenario inference. All inputs are declared primitives or derived
states with a concrete producer in build_v2.py or this module.
"""
from __future__ import annotations


def register_remaining(add, index):
    def source(tech):
        description = index[tech]["description"]
        stop = description.find(". ")
        return description[:stop + 1] if stop >= 0 else description

    def a(tech, label, head, body, confidence, reason, mapping):
        add(tech, label, head, body, source(tech), confidence, reason, mapping)

    # Shared joins retain the satellite and destination component. These are
    # graph mechanics, not separate SPARTA achievements.
    add("HELPER", "Command Reaches Writable Unit", "writableUnit(Sat, Unit)",
        "missionCommandSubmission(Sat, Uplink), flow(Uplink, GroundTx, Comms), componentOf(Comms, Sat), flow(Bus, Comms, Unit), carries(Bus, command), componentOf(Unit, Sat), func(Unit, configuration_write)",
        "", "M", "The selected command route must actually reach a unit with a writable configuration function.",
        "Command flow and internal flow to the same spacecraft unit")
    add("HELPER", "Lateral Reach To Writable Unit", "writableUnit(Sat, Unit)",
        "lateralReach(Sat, Unit), componentOf(Unit, Sat), func(Unit, configuration_write)",
        "", "M", "A previously established lateral path reaches the same writable unit.",
        "Lateral path and unit function")
    add("HELPER", "Reach Software Load Function", "softwareLoadReach(Sat, Unit)",
        "initialAccess(Sat, on_orbit_update), componentOf(Unit, Sat), func(Unit, software_package_load)",
        "", "M", "The update route and software load function exist on this spacecraft.",
        "Update path and software load function")

    # Resource acquisition may also start from compromise of a third-party
    # vehicle. Mere knowledge of a crosslink is insufficient.
    a("RD-0002.03", "Control Third Party Spacecraft", "attackerControls(ThirdSat, satellite)",
      "asset(ThirdSat, satellite), componentOf(ThirdUnit, ThirdSat), operatedBy(ThirdUnit, Operator), asset(Operator, partner), codeExecution(ThirdSat, onboard)",
      "L", "Third-party spacecraft control is a conditional scenario after code execution on that same spacecraft, not after merely reaching its crosslink.",
      "Third-party spacecraft and onboard code execution")
    a("RD-0001.03", "Acquire And Launch Spacecraft", "attackerControls(Resource, satellite)",
      "procurementOption(Resource, Provider, satellite), launchServiceAvailable(Provider)",
      "M", "A procured spacecraft and a service right from the same provider form a launch-enabled acquisition route.",
      "Procured spacecraft and launch service right")

    a("EX-0001.02", "Replay Recorded Bus Traffic", "busReplay(Sat, Target)",
      "attackerDataCopy(Sat, bus_frame, Store), records(Store, Bus, bus_frame), flow(Bus, Source, Target), componentOf(Source, Sat), componentOf(Target, Sat), lateralReach(Sat, Source)",
      "M", "A copied recording and a controlled injection point must refer to the same internal bus.",
      "Bus recording, internal bus and reached source unit")
    a("EX-0001", "Replay Recorded Command", "replayEffect(Sat, command)",
      "replaySubmitted(Sat, Uplink)", "M", "A submitted authentic replay is one RF replay branch; command acceptance is conditional.",
      "Recorded uplink and replay transmitter")
    a("EX-0001", "Replay Recorded Bus Message", "replayEffect(Sat, bus_frame)",
      "busReplay(Sat, Target)", "M", "An internal bus replay is an alternative to RF replay.",
      "Copied bus traffic and controlled bus source")

    a("EX-0002", "Execute On Geofence", "timedExecution(Sat, geofence)",
      "malwareInstalled(Sat), scenarioEvent(Sat, geofence_trigger), componentOf(Nav, Sat), func(Nav, navigation_solution)",
      "L", "Installed logic can watch the modeled geometric trigger; a real orbital match is scenario dependent.",
      "Installed code, navigation function and scenario trigger")
    a("EX-0003", "Change Authentication Policy", "securityControlChanged(Sat, authentication)",
      "writableUnit(Sat, Auth), role(Auth, authentication), func(Auth, configuration_write)",
      "M", "A command or lateral path reaches the authentication unit and can change its configuration.",
      "Authentication unit and writable path")
    a("EX-0003", "Patch Authentication Code", "securityControlChanged(Sat, authentication)",
      "codeAltered(Sat, flight_software), componentOf(Auth, Sat), role(Auth, authentication)",
      "M", "Changed flight code can alter authentication in an identified authentication component.",
      "Flight code alteration and authentication unit")
    a("EX-0004", "Alter Boot Image", "codeAltered(Sat, boot_chain)",
      "initialAccess(Sat, on_orbit_update), groundWriteAccess(Store, Sat), stores(Store, boot_image, Sat), componentOf(Boot, Sat), func(Boot, boot_image_load)",
      "M", "A writable boot image on the update route can alter the next boot chain.",
      "Boot image store and boot loader")
    a("EX-0004", "Alter Boot Interface", "codeAltered(Sat, boot_chain)",
      "initialAccess(Sat, atlo), componentOf(Boot, Sat), hasInterface(Boot, test_debug), attackerControls(Tool, maintenance_tool), physicalOpportunity(Tool, Boot, test_access)",
      "L", "Prelaunch physical debug access is a possible boot-memory manipulation route.",
      "Boot debug interface and maintenance tool")
    a("EX-0005.01", "Attempt Hardware Design Flaw", "hardwareFlawAttempt(Sat, Unit)",
      "attackerControls(Tool, exploit_tool), toolTargetRole(Tool, hardware), componentOf(Unit, Sat), hasInterface(Unit, test_debug), attackerControls(Probe, maintenance_tool), physicalOpportunity(Probe, Unit, test_access)",
      "L", "A targeted tool and test access permit an attempt; applicability of a real flaw is not established by the DFD.",
      "Exploit tool, hardware interface and physical opportunity")
    a("EX-0005.02", "Issue Low Level Hardware Command", "hardwareEffect(Sat, hardware_command)",
      "writableUnit(Sat, Unit), func(Unit, maintenance_command)",
      "M", "A reached unit must expose the low-level maintenance command function.",
      "Writable spacecraft hardware unit and maintenance function")
    a("EX-0005.02", "Reprogram Hardware Logic", "codeAltered(Sat, programmable_logic)",
      "writableUnit(Sat, Unit), func(Unit, programmable_logic_load)",
      "L", "A reached programmable logic load command can change implementation; command acceptance remains conditional.",
      "Writable programmable logic unit and load function")
    for kind in ("hardware_command",):
        a("EX-0005", "Exploit Hardware Layer", "hardwareLayerAffected(Sat)",
          f"hardwareEffect(Sat, {kind})", "M", "This is one documented hardware-layer route.",
          f"Hardware effect {kind}")
    a("EX-0006", "Change Link Encryption Setting", "securityControlChanged(Sat, encryption)",
      "writableUnit(Sat, Crypto), role(Crypto, cryptography), func(Crypto, encryption_control)",
      "M", "The crypto setting is changed through a reached configuration interface, not assumed absent initially.",
      "Cryptography component and writable path")
    a("EX-0007", "Induce Single Event Upset", "hardwareEffect(Sat, single_event_upset)",
      "attackerControls(Source, emp_asset), componentOf(Unit, Sat), physicalOpportunity(Source, Unit, emp_exposure)",
      "L", "Energy delivery can produce an upset but the affected bit and resulting execution remain uncertain.",
      "Attacker EMP asset and physical opportunity")
    a("EX-0008.01", "Execute At Absolute Time", "timedExecution(Sat, absolute)",
      "malwareInstalled(Sat), scenarioEvent(Sat, absolute_time_trigger), componentOf(Clock, Sat), func(Clock, timekeeping)",
      "L", "Installed logic and an onboard clock can respond to a scenario time trigger.",
      "Installed code, timekeeping unit and scenario event")
    a("EX-0008.02", "Execute After Event", "timedExecution(Sat, relative)",
      "malwareInstalled(Sat), scenarioEvent(Sat, reference_event), componentOf(Clock, Sat), func(Clock, timekeeping)",
      "L", "Installed logic can count from the explicitly selected reference event.",
      "Installed code, timekeeping unit and scenario event")
    for kind in ("absolute", "relative"):
        a("EX-0008", "Execute Timed Logic", "timedExecution(Sat, scheduled)",
          f"timedExecution(Sat, {kind})", "M", "Absolute and relative triggers are separate routes.",
          f"Timed execution {kind}")

    # The exploit branches are deliberately L: a targeted tool and reachable
    # parser do not prove that a particular unpublished vulnerability exists.
    for tech, target_role, input_kind, label in (
        ("EX-0009.01", "flight_software", "command", "Exploit Flight Software Input"),
        ("EX-0009.02", "operating_system", "software_update", "Exploit Operating System Input"),
        ("EX-0009.03", "cots_foss", "command", "Exploit Known Software Defect"),
    ):
        a(tech, label, f"codeExecution(Sat, {target_role})",
          f"cyberCapability(Tool, exploit_tool), toolTargetRole(Tool, {target_role}), componentOf(Unit, Sat), role(Unit, {target_role}), flow(Input, Source, Unit), carries(Input, {input_kind}), initialAccess(Sat, rogue_entity)" + (", designKnowledge(Sat), knowledge(Sat, software_design)" if target_role == "cots_foss" else ""),
          "L", "The modeled input path and scoped tool support a possible exploit; product-specific applicability remains unverified.",
          f"Target {target_role}, input flow and attacker exploit tool")
        a("EX-0009", "Exploit Onboard Code", "codeExecution(Sat, onboard)",
          f"codeExecution(Sat, {target_role})", "M", "A specific code-flaw route satisfies the parent technique.",
          f"Code execution in {target_role}")

    a("EX-0010", "Install Poisoned Dependency", "malwareInstalled(Sat)",
      "supplyChainPoisoned(Sat, software_dependency), componentOf(Loader, Sat), func(Loader, software_package_load)",
      "M", "A poisoned dependency enters through a spacecraft software load function.",
      "Poisoned supplier artifact and software loader")
    a("EX-0010", "Install Poisoned Update", "malwareInstalled(Sat)",
      "supplyChainPoisoned(Sat, update_package), softwareLoadReach(Sat, Loader)",
      "M", "A poisoned update reaches an identified software load function.",
      "Poisoned update and spacecraft loader")
    a("EX-0010", "Load Malicious Code Through Update", "malwareInstalled(Sat)",
      "softwareLoadReach(Sat, Loader), attackerControls(Payload, exploit_tool), toolTargetRole(Payload, software_package)",
      "L", "An attacker-controlled package can be presented to the update loader; signature acceptance is conditional.",
      "Update access, software load function and payload tool")
    for tech, kind, label, required in (
        ("EX-0010.01", "ransomware", "Run Ransomware", "stores(Store, payload_science, Sat)"),
        ("EX-0010.02", "wiper", "Run Wiper", "stores(Store, payload_science, Sat)"),
        ("EX-0010.04", "bootkit", "Run Bootkit", "codeAltered(Sat, boot_chain)"),
    ):
        a(tech, label, f"maliciousCodeEffect(Sat, {kind})",
          f"malwareInstalled(Sat), {required}", "M", "Installed malicious code has a matching target for this variant.",
          f"Installed malware and target for {kind}")

    a("EX-0011", "Use Safe Mode Protections", "safeModeAbused(Sat)",
      "initialMode(Sat, safe), missionCommandSubmission(Sat, Uplink), safeModeFeature(Uplink, reduced_protection)",
      "M", "Safe mode and an explicitly reduced protection are required on a real command route.",
      "Satellite starting mode, safe protection and command path")
    a("EX-0011", "Use Safe Recovery Command", "safeModeAbused(Sat)",
      "initialMode(Sat, safe), missionCommandSubmission(Sat, Uplink), componentOf(Unit, Sat), safeCallable(Unit, safe_recovery)",
      "M", "A selected recovery action is callable in safe mode through the mission command route.",
      "Safe callable function and command path")

    value_cases = (
        ("EX-0012.01", "register", "register_bank", "Change Device Register"),
        ("EX-0012.02", "routing_table", "cdh", "Change Internal Routing Table"),
        ("EX-0012.03", "memory", "file_system", "Write Onboard Memory"),
        ("EX-0012.04", "subscriber_table", "cdh", "Change Subscriber Table"),
        ("EX-0012.05", "schedule", "cdh", "Change Scheduling Parameters"),
        ("EX-0012.06", "payload_data", "payload", "Change Payload Data"),
        ("EX-0012.07", "propulsion", "propulsion", "Change Propulsion Values"),
        ("EX-0012.08", "attitude", "adcs", "Change Attitude Values"),
        ("EX-0012.09", "power", "eps", "Change Power Values"),
        ("EX-0012.10", "command_handling", "cdh", "Change Command Handling Values"),
        ("EX-0012.11", "watchdog", "watchdog", "Change Watchdog Values"),
        ("EX-0012.12", "clock", "clock", "Change System Clock"),
        ("EX-0012.13", "ai_training", "ai_model", "Poison AI Training Data"),
    )
    for tech, kind, unit_role, label in value_cases:
        a(tech, label, f"onboardValueChanged(Sat, {kind})",
          f"writableUnit(Sat, Unit), role(Unit, {unit_role})", "M",
          "A reached writable unit of the stated role is the direct modification surface; the specific altered value is a scenario choice.",
          f"Writable {unit_role} component and its command or lateral path")
        a("EX-0012", "Change Onboard Value", "onboardValueChanged(Sat, onboard)",
          f"onboardValueChanged(Sat, {kind})", "M", "This specific changed value is one parent on-board-value route.",
          f"Changed {kind} state")
    a("EX-0013.01", "Flood With Valid Commands", "flooding(Sat, Comms)",
      "missionCommandSubmission(Sat, Uplink), flow(Uplink, GroundTx, Comms), componentOf(Comms, Sat), func(Comms, command_receive)",
      "M", "A real command route and receiving function permit a high-volume valid-command branch.",
      "Mission command route and spacecraft receiver")

    a("EX-0014.01", "Spoof Onboard Time", "spoofedInput(Sat, time)",
      "writableUnit(Sat, Clock), role(Clock, clock)", "M",
      "The attacker can bias the onboard time value through an identified writable clock.",
      "Writable onboard clock")
    a("EX-0014.02", "Spoof Internal Bus Message", "spoofedInput(Sat, bus_frame)",
      "lateralReach(Sat, Source), flow(Bus, Source, Target), carries(Bus, bus_frame), componentOf(Source, Sat), componentOf(Target, Sat)",
      "M", "A controlled source must have a directed bus flow to the subscriber receiving the forged frame.",
      "Internal bus flow and reached source component")
    a("EX-0014.03", "Spoof Sensor Measurement", "spoofedInput(Sat, sensor_data)",
      "lateralReach(Sat, Source), flow(SensorFlow, Source, Consumer), carries(SensorFlow, sensor_data), componentOf(Source, Sat), componentOf(Consumer, Sat), role(Consumer, sensor_processor)",
      "M", "A reached source sends the forged sensor data to a processing component on the same spacecraft.",
      "Sensor data flow and reached source")
    a("EX-0014.04", "Spoof PNT Signal", "spoofedInput(Sat, pnt)",
      "attackerControls(Spoofer, pnt_spoofer), flow(PntFlow, Source, Receiver), flowKind(PntFlow, environment_signal), carries(PntFlow, pnt), componentOf(Receiver, Sat), role(Receiver, pnt_receiver), link(Spoofer, Receiver, PntFlow, rf_signal)",
      "M", "A controlled PNT spoofer must be computed to reach the actual PNT receiver flow.",
      "Attacker PNT spoofer, PNT receiver and computed RF reach")
    a("EX-0014.05", "Spoof Missile Signature", "spoofedInput(Sat, missile_signature)",
      "attackerControls(Decoy, decoy), componentOf(Sensor, Sat), role(Sensor, early_warning_sensor), physicalOpportunity(Decoy, Sensor, sensor_field_of_view)",
      "L", "A decoy in the sensor field of view can present a false target; actual classification remains uncertain.",
      "Attacker decoy, early warning sensor and computed observation opportunity")
    for kind in ("time", "bus_frame", "sensor_data", "pnt", "missile_signature"):
        a("EX-0014", "Spoof Trusted Input", "spoofedInput(Sat, trusted)",
          f"spoofedInput(Sat, {kind})", "M", "The specific forged input is one parent spoofing route.",
          f"Spoofed {kind} input")
    a("EX-0015", "Analyze Physical Side Channel", "knowledge(Sat, side_channel_inference)",
      "sideChannelData(Sat, power)", "L", "Measured power variation supports inference but does not establish recovery of a secret.",
      "Measured power side channel")
    for kind in ("em", "thermal", "timing"):
        a("EX-0015", "Analyze Physical Side Channel", "knowledge(Sat, side_channel_inference)",
          f"sideChannelData(Sat, {kind})", "L", "Measured side-channel variation supports inference, not guaranteed secret recovery.",
          f"Measured {kind} side channel")

    a("EX-0016.03", "Jam PNT Reception", "pntJammed(Sat, PntFlow)",
      "counterspaceCapability(Jammer, jammer), flow(PntFlow, Source, Receiver), flowKind(PntFlow, environment_signal), carries(PntFlow, pnt), componentOf(Receiver, Sat), role(Receiver, pnt_receiver), link(Jammer, Receiver, PntFlow, rf_signal)",
      "M", "A jammer must reach the same receiver and frequency flow used for PNT reception.",
      "Attacker jammer, PNT flow and computed RF reach")
    for state, flow_var in (("uplinkJammed", "Uplink"), ("downlinkJammed", "Downlink"), ("pntJammed", "PntFlow")):
        a("EX-0016", "Deny RF Signal", "signalDenied(Sat)",
          f"{state}(Sat, {flow_var})", "M", "An identified jammed RF flow is one jamming branch.",
          f"Jammed RF flow from {state}")

    a("EX-0017.01", "Strike With Direct Ascent Asset", "physicalDamage(Sat, Unit, kinetic)",
      "attackerControls(Weapon, kinetic_asset), toolTargetRole(Weapon, direct_ascent), componentOf(Unit, Sat), physicalOpportunity(Weapon, Unit, intercept)",
      "L", "A controlled launch asset and computed intercept opportunity make a strike possible, not certain.",
      "Direct ascent attacker asset and intercept opportunity")
    a("EX-0017.02", "Strike With Coorbital Asset", "physicalDamage(Sat, Unit, kinetic)",
      "attackerControls(Weapon, satellite), componentOf(Unit, Sat), physicalOpportunity(Weapon, Unit, intercept)",
      "L", "A controlled on-orbit asset has to reach the target at a computed intercept opportunity.",
      "Attacker spacecraft and intercept opportunity")
    a("EX-0017", "Inflict Kinetic Damage", "physicalEffectOn(Sat, Unit, kinetic)",
      "physicalDamage(Sat, Unit, kinetic)", "M", "A physical collision route supports the parent kinetic technique on this same unit.",
      "Kinetic damage state")
    for tech, resource, kind, label in (
        ("EX-0018.01", "emp_asset", "emp_exposure", "Apply Electromagnetic Pulse"),
        ("EX-0018.02", "laser_hpm", "laser_exposure", "Dazzle Or Damage With Laser"),
        ("EX-0018.03", "laser_hpm", "hpm_exposure", "Apply High Power Microwave"),
    ):
        a(tech, label, f"physicalEffectOn(Sat, Unit, {kind})",
          f"attackerControls(Weapon, {resource}), componentOf(Unit, Sat), physicalOpportunity(Weapon, Unit, {kind})",
          "L", "A controlled energy asset and a computed opportunity reach the same target unit; severity is conditional.",
          f"Attacker {resource} and computed {kind}")
        a("EX-0018", "Inflict Nonkinetic Effect", "physicalEffectOn(Sat, Unit, nonkinetic)",
          f"physicalEffectOn(Sat, Unit, {kind})", "M", "The energy-delivered effect retains the specific target unit.",
          f"Nonkinetic effect on unit through {kind}")

    # Defense evasion effects share the changed value and the affected
    # reporting path. A data store merely existing never grants edit access.
    a("DE-0001", "Disable Fault Response", "evasionEffect(Sat, fault_management)",
      "onboardValueChanged(Sat, watchdog), componentOf(Fdir, Sat), func(Fdir, watchdog_fdir)",
      "M", "A watchdog value change affects a spacecraft with an identified fault-response function.",
      "Watchdog configuration and fault management unit")
    a("DE-0001", "Patch Fault Response Code", "evasionEffect(Sat, fault_management)",
      "codeAltered(Sat, flight_software), componentOf(Fdir, Sat), func(Fdir, watchdog_fdir)",
      "L", "Changed flight code may suppress fault handling; the exact patch is not established.",
      "Flight code change and fault management unit")
    a("DE-0002.01", "Inhibit Ground Telemetry Processing", "telemetryHidden(Sat, ground)",
      "groundWriteAccess(Service, Sat), role(Service, telemetry_processor), componentOf(Service, Station), groundRole(Station, Sat, Role)",
      "M", "A write-scoped ground foothold reaches the mission telemetry processor, not just an unrelated ground host.",
      "Ground telemetry processor, mission station and write access")
    a("DE-0002.02", "Jam Telemetry Downlink", "telemetryHidden(Sat, rf_downlink)",
      "downlinkJammed(Sat, Downlink), carries(Downlink, telemetry)",
      "M", "The jammed flow is explicitly a telemetry downlink.",
      "Telemetry downlink and jammer reach")
    a("DE-0002.03", "Suppress Onboard Telemetry", "telemetryHidden(Sat, onboard)",
      "writableUnit(Sat, Radio), role(Radio, com), func(Radio, telemetry_transmit)",
      "M", "A reached communications unit can change telemetry transmission at its source.",
      "Spacecraft communications unit and writable path")
    for kind in ("ground", "rf_downlink", "onboard"):
        a("DE-0002", "Obscure Downlink Visibility", "telemetryHidden(Sat, any)",
          f"telemetryHidden(Sat, {kind})", "M", "This concrete telemetry-chain segment is one parent downlink-deception route.",
          f"Telemetry suppression at {kind}")

    evasion_values = (
        ("DE-0003.01", "vehicle_command_counter", "command_counter", "Hide Accepted Command Count"),
        ("DE-0003.02", "rejected_command_counter", "rejected_command_counter", "Hide Rejected Command Count"),
        ("DE-0003.08", "received_commands", "command_history", "Edit Received Command History"),
    )
    for tech, effect, data_kind, label in evasion_values:
        a(tech, label, f"evasionValueChanged(Sat, {effect})",
          f"writableUnit(Sat, Store), stores(Store, {data_kind}, Sat)",
          "M", "The target record exists in a store that a prior attack path can actually write.",
          f"Writable onboard store containing {data_kind}")
    receiver_values = (
        ("DE-0003.03", "receiver_mode", "receiver_mode", "Change Receiver Enable Mode"),
        ("DE-0003.04", "receiver_strength", "agc_config", "Change Receiver Strength Setting"),
        ("DE-0003.05", "receiver_lock", "lock_mode", "Change Receiver Lock Indicator"),
        ("DE-0003.06", "downlink_mode", "telemetry_mode", "Change Telemetry Downlink Mode"),
    )
    for tech, effect, function, label in receiver_values:
        a(tech, label, f"evasionValueChanged(Sat, {effect})",
          f"writableUnit(Sat, Radio), role(Radio, com), func(Radio, {function})",
          "M", "The reached communications unit exposes the specific receiver or downlink setting.",
          f"Writable communications unit and {function} function")
    a("DE-0003.07", "Change Cryptographic Mode", "evasionValueChanged(Sat, crypto_mode)",
      "securityControlChanged(Sat, encryption)", "M", "An altered crypto control can change the reported or applied cryptographic mode.",
      "Altered cryptography setting")
    a("DE-0003.09", "Shift Reported System Time", "evasionValueChanged(Sat, system_clock)",
      "onboardValueChanged(Sat, clock)", "M", "The changed clock is the value used by event and telemetry timestamps.",
      "Altered onboard clock")
    a("DE-0003.10", "Corrupt GPS Ephemeris View", "evasionValueChanged(Sat, gps_ephemeris)",
      "spoofedInput(Sat, pnt), componentOf(Receiver, Sat), role(Receiver, pnt_receiver)",
      "L", "A spoofed PNT source may bias the ephemeris view; a specific log overwrite is not shown.",
      "Spoofed PNT receiver input")
    a("DE-0003.11", "Change Watchdog Evidence", "evasionValueChanged(Sat, watchdog)",
      "onboardValueChanged(Sat, watchdog)", "M", "Changed watchdog settings can reshape resets and retained traces.",
      "Altered watchdog configuration")
    a("DE-0003.12", "Poison Monitoring Model", "evasionValueChanged(Sat, ai_monitor)",
      "onboardValueChanged(Sat, ai_training), componentOf(Model, Sat), role(Model, ai_model)",
      "M", "An AI model and altered training data are both present on the same spacecraft.",
      "AI model and altered training data")
    a("DE-0003.13", "Suppress Trusted Process Reports", "evasionValueChanged(Sat, trusted_reporting)",
      "maliciousCodeEffect(Sat, process_injection), componentOf(Process, Sat), role(Process, telemetry_handler)",
      "M", "Injected trusted telemetry process can filter its own reporting.",
      "Injected telemetry handler")
    for kind in ("vehicle_command_counter", "rejected_command_counter", "receiver_mode",
                 "receiver_strength", "receiver_lock", "downlink_mode", "crypto_mode",
                 "received_commands", "system_clock", "gps_ephemeris", "watchdog",
                 "ai_monitor", "trusted_reporting"):
        a("DE-0003", "Obscure Onboard Reporting Value", "evasionEffect(Sat, value_obfuscation)",
          f"evasionValueChanged(Sat, {kind})", "M", "A specific altered reporting value is a parent obfuscation route.",
          f"Altered reporting value {kind}")

    a("DE-0004", "Masquerade With Mission Credential", "evasionEffect(Sat, masquerading)",
      "groundCommandAccess(Service, Sat), persistentGroundAccess(Service, Sat)",
      "M", "A scoped mission command credential makes this activity appear to originate from an authorized service.",
      "Ground service, command credential and persistent access")
    a("DE-0004", "Masquerade On Internal Bus", "evasionEffect(Sat, masquerading)",
      "spoofedInput(Sat, bus_frame)", "M", "A forged bus frame presents an apparent legitimate internal origin.",
      "Forged internal bus source")
    a("DE-0004", "Infer Auth Timing And Masquerade", "evasionEffect(Sat, masquerading)",
      "sideChannelData(Sat, thermal), capturedTraffic(Sat, Uplink, command), flow(Uplink, GroundTx, Receiver), componentOf(Receiver, Sat), attackerControls(Tx, rf_transmitter), link(Tx, Receiver, Uplink, rf_frame), attackerKeyMaterial(Sat)",
      "L", "Thermal observation may help align an imitation; a captured command, key and matching RF reach are still required. The original text does not guarantee key extraction from thermal data.",
      "Thermal side channel, captured command, key material and RF transmitter")
    a("DE-0005", "Conceal Activity In Safe Mode", "evasionEffect(Sat, safe_mode)",
      "safeModeAbused(Sat), flow(Downlink, Radio, GroundRx), componentOf(Radio, Sat), flowKind(Downlink, downlink), safeModeFeature(Downlink, reduced_telemetry)",
      "M", "Safe-mode action and reduced reporting coincide on the same spacecraft.",
      "Satellite safe mode and reduced telemetry feature")
    a("DE-0006", "Modify Execution Whitelist", "evasionEffect(Sat, whitelist)",
      "writableUnit(Sat, Guard), role(Guard, execution_guard), func(Guard, whitelist_control)",
      "M", "The whitelist must reside in a reached unit with a whitelist-control function.",
      "Writable execution guard and whitelist function")
    a("DE-0007", "Hide Activity With Rootkit", "evasionEffect(Sat, rootkit)",
      "maliciousCodeEffect(Sat, rootkit)", "M", "The rootkit route follows the corresponding malicious-code installation.",
      "Installed rootkit")
    a("DE-0008", "Hide Activity With Bootkit", "evasionEffect(Sat, bootkit)",
      "maliciousCodeEffect(Sat, bootkit)", "M", "The bootkit route follows alteration of the boot chain and installed code.",
      "Installed bootkit")

    a("DE-0009.01", "Conceal Within Debris Field", "physicalConcealment(Sat, debris)",
      "attackerControls(Platform, satellite), scenarioEvent(Sat, debris_field), componentOf(Unit, Sat), physicalOpportunity(Platform, Unit, proximity)",
      "L", "The attacker asset must actually share the scenario geometry of the debris field.",
      "Attacker spacecraft, debris scenario and proximity opportunity")
    a("DE-0009.02", "Use Space Weather As Cover", "physicalConcealment(Sat, space_weather)",
      "scenarioEvent(Sat, space_weather), signalDenied(Sat)",
      "L", "The selected disturbance and the attack effect coincide; attribution remains an analyst inference.",
      "Space weather scenario and RF denial")
    a("DE-0009.03", "Draw Premature Intercept", "physicalConcealment(Sat, decoy_intercept)",
      "spoofedInput(Sat, missile_signature), scenarioEvent(Sat, defensive_intercept)",
      "L", "A false missile signature and a modeled defensive reaction are both needed for this effect.",
      "Decoy signature and defensive response scenario")
    a("DE-0009.04", "Deceive Onboard Space Awareness", "physicalConcealment(Sat, onboard_sda)",
      "spoofedInput(Sat, sensor_data), componentOf(Sensor, Sat), role(Sensor, space_awareness_sensor)",
      "L", "A spoofed sensor input may mislead an onboard awareness function; specific classification is uncertain.",
      "Spoofed sensor flow and onboard awareness sensor")
    a("DE-0009.05", "Corrupt Ground Space Awareness", "physicalConcealment(Sat, ground_sda)",
      "groundWriteAccess(Service, Sat), role(Service, ground_sda_processor)",
      "L", "A write-scoped route to the ground SDA processor can corrupt its view; effect depends on the data changed.",
      "Ground SDA processing service and write access")
    for kind in ("debris", "space_weather", "decoy_intercept", "onboard_sda", "ground_sda"):
        a("DE-0009", "Conceal Physical Activity", "evasionEffect(Sat, physical_concealment)",
          f"physicalConcealment(Sat, {kind})", "M", "This specific physical concealment route belongs to the parent technique.",
          f"Physical concealment {kind}")
    a("DE-0010", "Overflow Event Log", "evasionEffect(Sat, log_overflow)",
      "flooding(Sat, Comms), asset(Sat, satellite), componentOf(Store, Sat), stores(Store, event_log, Sat)",
      "M", "High-volume commands or frames can fill the event log stored on the same spacecraft.",
      "Flooded spacecraft and event log store")
    a("DE-0011", "Evade With Valid Credential", "evasionEffect(Sat, credentialed)",
      "groundCommandAccess(Service, Sat), attackerControls(Cred, credential), credentialScope(Cred, Service, command)",
      "M", "A valid scoped command credential conceals the unauthorized actor within a legitimate login path.",
      "Mission command service and scoped credential")
    # Impact is a consequence of a changed system state, not a synonym for
    # obtaining access. Each branch states the affected state explicitly.
    configuration_kinds = ("register", "routing_table", "schedule", "propulsion", "attitude",
                           "power", "command_handling", "watchdog", "crypto_mode", "receiver_mode")
    for kind in configuration_kinds:
        body = ("securityControlChanged(Sat, encryption)" if kind == "crypto_mode"
                else "evasionValueChanged(Sat, receiver_mode)" if kind == "receiver_mode"
                else f"onboardValueChanged(Sat, {kind})")
        a("IMP-0009", "Alter Spacecraft Configuration", "impact(Sat, 'IMP-0009')",
          body, "M", "An identified authoritative setting is altered; this is a configuration impact route.",
          f"Altered configuration state {kind}")
    for body, mapping in (
        ("onboardValueChanged(Sat, payload_data)", "Altered payload data"),
        ("spoofedInput(Sat, sensor_data)", "Forged sensor measurement"),
        ("spoofedInput(Sat, pnt)", "Forged navigation data"),
        ("evasionValueChanged(Sat, received_commands)", "Altered command history"),
    ):
        a("IMP-0010", "Alter Spacecraft Data", "impact(Sat, 'IMP-0010')",
          body, "M", "The information itself is changed in use or storage.", mapping)
    for body, mapping in (
        ("codeAltered(Sat, boot_chain)", "Altered boot implementation"),
        ("codeAltered(Sat, flight_software)", "Altered flight implementation"),
        ("malwareInstalled(Sat)", "Installed malicious implementation"),
        ("codeAltered(Sat, programmable_logic)", "Altered programmable implementation"),
    ):
        a("IMP-0012", "Alter Spacecraft Implementation", "impact(Sat, 'IMP-0012')",
          body, "M", "The controlling implementation is changed or replaced.", mapping)
    for body, mapping in (
        ("onboardValueChanged(Sat, clock)", "Changed onboard time reference"),
        ("spoofedInput(Sat, time)", "Forged time input"),
        ("spoofedInput(Sat, pnt)", "Forged PNT timing input"),
    ):
        a("IMP-0014", "Alter Spacecraft Timing", "impact(Sat, 'IMP-0014')",
          body, "M", "The time reference or distributed timing input changes.", mapping)

    # Reviewed cross-tech consumers. These require the actual changed state;
    # access, observation, or a scheduled trigger alone does not imply impact.
    for kind in ("command", "bus_frame"):
        a("IMP-0011", "Duplicate Command Or Data Flow", "impact(Sat, 'IMP-0011')",
          f"replayEffect(Sat, {kind})", "M", "Replaying the same accepted flow changes its duplication or sequence.",
          f"Replay of {kind} traffic")
    a("IMP-0011", "Deny RF Data Flow", "impact(Sat, 'IMP-0011')",
      "signalDenied(Sat)", "M", "RF jamming alters availability of the targeted command or data flow.",
      "Jammed RF flow")
    a("IMP-0011", "Suppress Telemetry Flow", "impact(Sat, 'IMP-0011')",
      "telemetryHidden(Sat, any)", "M", "Inhibited telemetry changes availability of the downlink data flow.",
      "Disrupted onboard, link or ground telemetry path")
    a("IMP-0011", "Redirect Modified Exfil Flow", "impact(Sat, 'IMP-0011')",
      "exfilPath(Sat, modified_communications), observedDownlink(Sat, Downlink), carries(Downlink, payload_science)",
      "L", "A changed communications path carries payload data and is observed on the downlink; actual redirection remains conditional.",
      "Modified communications exfil path and payload downlink")
    a("IMP-0011", "Use Out Of Band Data Flow", "impact(Sat, 'IMP-0011')",
      "exfilPath(Sat, out_of_band), observedDownlink(Sat, Downlink), carries(Downlink, payload_science)",
      "L", "An out-of-band path and observed payload downlink together support a flow-change branch.",
      "Out-of-band path and payload downlink")
    a("IMP-0010", "Alter Reported Data", "impact(Sat, 'IMP-0010')",
      "evasionEffect(Sat, value_obfuscation)", "M", "Obfuscated reported values change the information operators receive.",
      "Altered telemetry and command history values")
    for kind in ("ransomware", "wiper"):
        a("IMP-0010", "Corrupt Stored Mission Data", "impact(Sat, 'IMP-0010')",
          f"maliciousCodeEffect(Sat, {kind})", "M", "This installed destructive code changes stored mission data.",
          f"Installed {kind} targeting mission data")
    a("IMP-0009", "Change Execution Allowlist", "impact(Sat, 'IMP-0009')",
      "evasionEffect(Sat, whitelist)", "M", "A changed allowlist is an authoritative access setting.",
      "Altered execution whitelist")
    a("IMP-0009", "Change Authentication Setting", "impact(Sat, 'IMP-0009')",
      "securityControlChanged(Sat, authentication)", "M", "An authentication policy or key selector is an authoritative configuration value.",
      "Changed authentication policy")
    for kind in ("rootkit", "bootkit"):
        a("IMP-0012", "Alter Reporting Implementation", "impact(Sat, 'IMP-0012')",
          f"evasionEffect(Sat, {kind})", "M", "Installed concealment code changes the implementation used for reporting.",
          f"Installed {kind} implementation")
    a("IMP-0013", "Exhaust Event Log Capacity", "impact(Sat, 'IMP-0013')",
      "evasionEffect(Sat, log_overflow)", "M", "Overflow consumes finite logging and telemetry-buffer capacity.",
      "Flooding and event log exhaustion")
    a("IMP-0007", "Repeat Native Export Function", "impact(Sat, 'IMP-0007')",
      "replayEffect(Sat, command), replayExportCaptured(Sat, Downlink)",
      "M", "The replayed command triggers and exposes the same existing data-export function.",
      "Replayed accepted export command and captured downlink")
    a("EX-0010", "Install Code After Exploit", "malwareInstalled(Sat)",
      "codeExecution(Sat, onboard), attackerControls(Payload, exploit_tool), toolTargetRole(Payload, software_package)",
      "L", "A successful on-board code-execution route can load an attacker-controlled package, subject to platform controls.",
      "Onboard code execution and malicious package")
    a("EX-0010", "Install Staged Payload", "malwareInstalled(Sat)",
      "stagedOperation(Sat), softwareLoadReach(Sat, Loader), attackerControls(Payload, exploit_tool), toolTargetRole(Payload, software_package)",
      "L", "The staged package and reached loader can form an update delivery branch.",
      "Staged delivery, update path and software loader")
    a("EX-0012.03", "Write Persistent Boot Memory", "onboardValueChanged(Sat, memory)",
      "persistentAccess(Sat, memory), componentOf(Boot, Sat), func(Boot, boot_image_load)",
      "M", "The altered persistent boot store is loaded by the boot chain on this spacecraft.",
      "Persistent boot-memory access and boot loader")
    a("EX-0003", "Alter Rekey Behavior", "securityControlChanged(Sat, authentication)",
      "persistentAccess(Sat, rekey)", "L", "A controlled rekey path may alter later authentication authority.",
      "Persistent rekey capability")
    a("IMP-0011", "Submit Masqueraded Command", "impact(Sat, 'IMP-0011')",
      "evasionEffect(Sat, masquerading), missionCommandSubmission(Sat, Uplink)",
      "L", "A command submitted under a masqueraded origin is an unauthorized command-flow change.",
      "Masqueraded command path and submitted uplink")
    a("IMP-0011", "Submit Credentialed Command", "impact(Sat, 'IMP-0011')",
      "evasionEffect(Sat, credentialed), missionCommandSubmission(Sat, Uplink)",
      "L", "An adversary's use of a legitimate credential can submit an unauthorized command.",
      "Credentialed command submission")
    a("IMP-0007", "Invoke Safe Recovery Function", "impact(Sat, 'IMP-0007')",
      "safeModeAbused(Sat), missionCommandSubmission(Sat, Uplink), componentOf(Unit, Sat), safeCallable(Unit, safe_recovery)",
      "L", "A callable native recovery function is used during the selected safe-mode branch.",
      "Safe recovery command and onboard callable function")
    a("IMP-0007", "Trigger Native Fault Response", "impact(Sat, 'IMP-0007')",
      "safeModeInduced(Sat), componentOf(Fdir, Sat), func(Fdir, watchdog_fdir)",
      "M", "The induced safe-mode response triggers an existing fault-management function.",
      "Induced safe-mode and native fault response")
    a("DE-0011", "Keep Credentialed Ground Session", "evasionEffect(Sat, credentialed)",
      "persistentGroundAccess(Service, Sat), groundCommandAccess(Service, Sat)",
      "M", "A persistent scoped ground session continues to use an authorized command service.",
      "Persistent ground service and command scope")
    a("EXF-0007", "Copy From Compromised Mission Store", "attackerDataCopy(Sat, Kind, Store)",
      "compromisedInfrastructureAvailable(Station), groundReadAccess(Store, Sat), componentOf(Store, Station), groundRole(Station, Sat, Role), stores(Store, Kind, Sat)",
      "M", "The compromised mission station has a separate read-scoped path to the specific stored item.",
      "Compromised station, scoped read access and data store")
    a("IMP-0012", "Retain Installed Software Backdoor", "impact(Sat, 'IMP-0012')",
      "persistentAccess(Sat, software_backdoor)", "M", "A persisting software backdoor changes implementation over subsequent boots.",
      "Persistent software backdoor")
    a("IMP-0012", "Coordinate Malicious Modules", "impact(Sat, 'IMP-0012')",
      "evasionEffect(Sat, component_collusion), malwareInstalled(Sat)",
      "L", "Colluding installed modules imply changed on-board code, although the precise modules are not proven distinct.",
      "Component collusion and installed code")
    for trigger in ("geofence", "scheduled"):
        a("IMP-0007", "Trigger Native Sequence", "impact(Sat, 'IMP-0007')",
          f"timedExecution(Sat, {trigger}), componentOf(Unit, Sat), func(Unit, autonomous_sequence)",
          "L", "The timed malicious logic may invoke an existing autonomous function; its chosen action is scenario dependent.",
          f"Timed trigger {trigger} and autonomous spacecraft function")
    a("IMP-0007", "Abuse Hardware Control Function", "impact(Sat, 'IMP-0007')",
      "hardwareLayerAffected(Sat), componentOf(Unit, Sat), func(Unit, hardware_control)",
      "L", "Hardware-level control may misuse an existing device function; the specific action must be selected for the scenario.",
      "Hardware layer effect and native hardware control function")
    a("IMP-0008", "Induce Fault Response After Upset", "impact(Sat, 'IMP-0008')",
      "hardwareEffect(Sat, single_event_upset), initialMode(Sat, operational), componentOf(Fdir, Sat), func(Fdir, watchdog_fdir)",
      "L", "An induced upset may force a fault-management mode transition; not every upset does so.",
      "Single event upset and active fault response")
    a("IMP-0011", "Interrupt Struck Downlink Unit", "impact(Sat, 'IMP-0011')",
      "physicalEffectOn(Sat, Unit, kinetic), role(Unit, com), flow(Downlink, Unit, GroundRx), flowKind(Downlink, downlink)",
      "L", "A strike on the actual transmitting unit may interrupt its drawn downlink.",
      "Kinetic strike on downlink communications unit")
    a("IMP-0011", "Interrupt Exposed Downlink Unit", "impact(Sat, 'IMP-0011')",
      "physicalEffectOn(Sat, Unit, nonkinetic), role(Unit, com), flow(Downlink, Unit, GroundRx), flowKind(Downlink, downlink)",
      "L", "An energy effect on the actual transmitter may interrupt this downlink; severity is uncertain.",
      "Nonkinetic effect on downlink communications unit")
    a("IMP-0010", "Corrupt Exposed Sensor Measurement", "impact(Sat, 'IMP-0010')",
      "physicalEffectOn(Sat, Sensor, nonkinetic), role(Sensor, sensor), flow(Data, Sensor, Consumer), carries(Data, sensor_data)",
      "L", "Sensor saturation or disturbance can change the data consumed downstream; the response is conditional.",
      "Nonkinetic exposure of sensor and sensor data flow")
    a("IMP-0010", "Inject False Missile Observation", "impact(Sat, 'IMP-0010')",
      "spoofedInput(Sat, missile_signature)", "M", "A false missile signature changes the observation data consumed by warning logic.",
      "Spoofed missile observation")
    a("IMP-0009", "Change Subscriber Configuration", "impact(Sat, 'IMP-0009')",
      "onboardValueChanged(Sat, subscriber_table)", "H", "Subscriber bindings are authoritative routing configuration.",
      "Altered subscriber table")
    a("IMP-0009", "Change Communications Configuration", "impact(Sat, 'IMP-0009')",
      "exfilPath(Sat, modified_communications)", "L", "An altered software-defined radio or transponder configuration can change the spacecraft communication profile.",
      "Modified communications path")
    a("IMP-0009", "Change Reported Crypto Profile", "impact(Sat, 'IMP-0009')",
      "evasionValueChanged(Sat, crypto_mode)", "M", "The cryptographic mode is an authoritative operating profile when the on-board value is changed.",
      "Altered cryptographic mode")
    a("IMP-0011", "Delay Commands Through Flooding", "impact(Sat, 'IMP-0011')",
      "flooding(Sat, Comms), asset(Sat, satellite), componentOf(Comms, Sat), func(Comms, finite_command_queue)",
      "L", "Flooding can delay or drop commands when this receiver has a finite command queue; it is not universal.",
      "Flooded receiver with finite command queue")
    a("IMP-0013", "Waste Propellant After Parameter Change", "impact(Sat, 'IMP-0013')",
      "onboardValueChanged(Sat, propulsion), componentOf(Thruster, Sat), role(Thruster, propulsion), func(Thruster, repeated_trim)",
      "L", "A changed propulsion parameter can drive repeated trims and consume finite propellant when that function is present.",
      "Altered propulsion values and repeated trim function")
    a("IMP-0014", "Lose PNT Time Synchronization", "impact(Sat, 'IMP-0014')",
      "pntJammed(Sat, PntFlow), componentOf(Clock, Sat), func(Clock, pnt_time_sync), scenarioEvent(Sat, pnt_holdover_expired)",
      "L", "PNT denial changes time synchronization only when the clock depends on PNT and holdover has expired.",
      "PNT jamming, PNT synchronized clock and holdover event")
