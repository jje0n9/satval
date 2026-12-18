"""SatVAL Predicate Dictionary — semantic descriptions for primitive/derived predicates

Referenced in LLM system prompts to guide correct predicate usage.
"""

from .config import LEGACY_RULES
from .models import ParsedRulesFile
from .parser import RulesParser

# Descriptions for the original SatVAL_rules.P vocabulary.

PRIMITIVE_DESCRIPTIONS: dict[str, str] = {
    'linkCapable/4': 'linkCapable(From, To, Dir, Quality) — communication link from From to To is feasible in direction Dir at Quality level Quality (Dir=uplink/downlink/isl, Quality=phys/frame)',
    'linkPrecedes/8': 'linkPrecedes(F1, T1, D1, Q1, F2, T2, D2, Q2) — first link event must occur before the second (temporal/procedural ordering for multi-pass link chaining)',
    'attacker/1': 'attacker(Att) — identifies an attacker entity',
    'satellite/1': 'satellite(Sat) — identifies a satellite system',
    'groundStation/1': 'groundStation(GS) — identifies a ground station system',
    'componentOf/2': 'componentOf(Comp, Host) — Comp is a component belonging to Host (satellite/ground station/attacker)',
    'internalBusConnection/2': 'internalBusConnection(Comp1, Comp2) — internal bus link between Comp1 and Comp2 within the same host (e.g. CAN bus)',
    'osintAvailable/1': 'osintAvailable(Sat) — open-source intelligence (OSINT) is available for Sat',
    'hasJammer/1': 'hasJammer(Att) — attacker possesses jamming equipment',
    'hasRFTransmitter/1': 'hasRFTransmitter(RFNode) — RFNode has RF transmit capability (hardware attribute, distinct from canUseRFTransmitter)',
    'hasRFReceiver/1': 'hasRFReceiver(RFNode) — RFNode has RF receive capability (hardware attribute, distinct from canUseRFReceiver)',
    'compLink/2': 'compLink(GS, Sat) — communication link relationship exists between ground station GS and satellite Sat',
    'vulExists/5': 'vulExists(Host, VulID, Prog, Range, Consequence) — vulnerability VulID affects program/protocol handler Prog on Host under exploit range Range with consequence Consequence (e.g. remoteExploit, localExploit, passiveExploit)',
    'networkServiceInfo/5': 'networkServiceInfo(Host, Prog, Proto, Port, Perm) — service Prog runs on Host at Proto/Port with Perm privilege',
    'localFileProtection/4': 'localFileProtection(Host, User, Perm, Path) — User has Perm access to Path on Host',
    'hacl/4': 'hacl(Src, Dst, Proto, Port) — network access allowed from Src to Dst over Proto/Port (access control policy)',
    'attackerLocated/1': 'attackerLocated(Loc) — attacker is located at network/physical location Loc',
    'isPayload/2': 'isPayload(Comp, Sat) — Comp is a payload on Sat (not a regular bus component)',
    'hasPhysicalAccess/2': 'hasPhysicalAccess(Att, Target) — attacker has physical access to Target',
    'supplyChainAccess/2': "supplyChainAccess(Att, Sat) — attacker has access to Sat's supply chain (development/manufacturing/integration/update)",
    'trustedRelationship/2': 'trustedRelationship(Ent, Sat) — trusted relationship exists between entity Ent and Sat (partner/operator/supplier)',
    'auxiliaryDevice/2': 'auxiliaryDevice(Dev, Sat) — Dev is an auxiliary device associated with Sat (removable storage, external diagnostic equipment etc.)',
    'atloAccess/2': "atloAccess(Att, Sat) — attacker has access to Sat's ATLO (Assembly, Test, Launch Operations) phase",
    'hostSpacecraft/2': 'hostSpacecraft(HostSat, PayloadSat) — HostSat hosts PayloadSat or a hosted payload',
    'launchVehicleInterface/2': 'launchVehicleInterface(LV, Sat) — launch vehicle interface LV is connected to Sat',
    'operatingMode/2': 'operatingMode(Entity, Mode) — current scenario mode of the named spacecraft or component',
    'missionData/2': 'missionData(Sat, DataType) — Sat holds/processes mission data of DataType',
    'hasOOBLink/1': 'hasOOBLink(Sat) — Sat has an out-of-band (OOB) communication link',
    'hasPNTReceiver/1': 'hasPNTReceiver(Comp) — Comp has PNT (Positioning, Navigation, Timing) receiver capability',
    'hasBootMemory/1': 'hasBootMemory(Comp) — Comp has boot memory / boot image storage',
    'writableCodeStore/1': "writableCodeStore(Comp) — Comp's code store is writable (firmware/code can be modified)",
    'providesFaultManagement/1': 'providesFaultManagement(Comp) — Comp provides fault management functionality',
    'hasAuthFunction/1': 'hasAuthFunction(Comp) — Comp performs authentication functions',
    'hasCryptoFunction/1': 'hasCryptoFunction(Comp) — Comp performs cryptographic functions',
    'hasProcessWhitelist/1': 'hasProcessWhitelist(Comp) — Comp has process whitelisting capability',
    'hasOperatingSystem/1': 'hasOperatingSystem(Comp) — Comp runs an operating system',
    'hasBootChain/1': 'hasBootChain(Comp) — Comp has a boot chain / secure boot sequence',
    'hasAuditLog/1': 'hasAuditLog(Comp) — Comp maintains an audit log',
    'inducesSideChannelFault/2': 'inducesSideChannelFault(Att, Target) — attacker can induce side-channel faults on Target (power/timing/EM interference)',
    'usesPNTState/1': 'usesPNTState(Comp) — Comp depends on PNT state values',
    'usesTimeTrigger/1': 'usesTimeTrigger(Comp) — Comp performs time-trigger-based operations',
    'observesSideChannel/2': "observesSideChannel(Att, Target) — attacker can observe Target's side-channel signals",
    'controlsOOBLink/2': "controlsOOBLink(Att, Sat) — attacker can control Sat's OOB link",
    'modifiableCommsConfig/1': "modifiableCommsConfig(Comp) — Comp's communication configuration is modifiable (frequency, routing, modulation, channel)",
    'payloadCommChannel/1': 'payloadCommChannel(Payload) — Payload has its own independent communication channel',
    'hasValidCredential/2': 'hasValidCredential(Att, Target) — attacker possesses valid credentials for Target',
    'isSDRComponent/1': 'isSDRComponent(Comp) — Comp is a software-defined radio (SDR) component',
    'sdrUpdatePath/1': 'sdrUpdatePath(Comp) — SDR update path exists for Comp',
    'payloadCommandPath/1': 'payloadCommandPath(Payload) — command delivery path exists to Payload',
    'hasVirtualizationBoundary/1': 'hasVirtualizationBoundary(Comp) — Comp has a virtualization / isolation boundary',
    'providesTelemetry/1': 'providesTelemetry(Comp) — Comp generates or provides telemetry',
    'modifiableOnBoardValues/1': "modifiableOnBoardValues(Comp) — Comp's on-board state values / config registers are modifiable",
    'hasHWFWAttackSurface/1': 'hasHWFWAttackSurface(Comp) — Comp has a hardware/firmware attack surface',
    'spaceProtocolInfo/5': 'spaceProtocolInfo(Comp, Dir, Prog, Proto, Mode) — Comp uses Prog with Proto protocol in Mode for Dir-direction communication',
    'rfLinkProto/1': 'rfLinkProto(Proto) — Proto is an RF link-based protocol',
    'rfUplinkCmdProto/1': 'rfUplinkCmdProto(Proto) — Proto is an RF protocol used for uplink commands',
    'protocolWeakness/6': 'protocolWeakness(Proto, Mode, Dir, VulID, Range, Consequence) — Proto has weakness VulID under Mode/Dir conditions',
    'uplinkFrameArtifact/5': 'uplinkFrameArtifact(Node, Path, Sat, Comp, Proto) — uplink frame artifact for Sat/Comp exists at Path on Node in Proto format',
    'downlinkFrameArtifact/5': 'downlinkFrameArtifact(Node, Path, Sat, Comp, Proto) — downlink frame artifact exists at Path on Node',
    'rfEndpoint/2': 'rfEndpoint(Comp, Dir) — Comp is an RF communication endpoint for direction Dir',
    'islEndpoint/1': 'islEndpoint(Comp) — Comp is an inter-satellite link (ISL) endpoint',
    'backupChannel/3': 'backupChannel(Sat, Chan, State) — Sat has backup channel Chan in State',
    'backupGroundPath/1': 'backupGroundPath(Chan) — Chan is a ground-path backup channel',
    'backupReceiverPath/1': 'backupReceiverPath(Chan) — Chan is a receiver-side backup path',
    'hwLogicFlaw/1': 'hwLogicFlaw(Comp) — Comp has a hardware logic flaw',
    'hwCommandPath/1': 'hwCommandPath(Comp) — hardware-level command path exists for Comp',
    'sideChannelByproduct/2': 'sideChannelByproduct(Comp, Kind) — Comp emits an observable side-channel byproduct of kind Kind (e.g. timing, traffic_pattern)',
    'propulsionSubsystem/1': 'propulsionSubsystem(Comp) — Comp belongs to or controls the propulsion subsystem',
    'electricalPowerSubsystem/1': 'electricalPowerSubsystem(Comp) — Comp belongs to or controls the electrical power subsystem',
    'payloadHostInterface/2': 'payloadHostInterface(Payload, Target) — trusted interface/path exists from hosted Payload to host-side Target component',
    'flatBusArchitecture/1': 'flatBusArchitecture(Sat) — Sat uses a flat/shared internal bus architecture with weak segmentation between peers',
    'controlPlaneService/2': 'controlPlaneService(Proto, Port) — protocol/port pair identifies a control-facing or command-plane service',
}

DERIVED_DESCRIPTIONS: dict[str, str] = {
    'impact/2': 'impact(Target, Type) — final mission/security impact of Type on Target (top-level outcome aggregate)',
    'onboardFunction/3': 'onboardFunction(Sat, Comp, Function) — component provides the named native spacecraft function',
    'nativeFunctionImpact/5': 'nativeFunctionImpact(Att, Sat, Comp, Function, Vector) — modeled impact via that native spacecraft function',
    'exfiltrated/3': 'exfiltrated(Att, Sat, DataType) — attacker successfully exfiltrated DataType data from Sat',
    'execCode/2': 'execCode(Host, User) — code execution achieved on Host with User privilege (canonical compromise state)',
    'netAccess/3': "netAccess(Host, Proto, Port) — network access achieved to Host's Proto/Port service",
    'accessFile/3': 'accessFile(Host, Perm, Path) — file access achieved to Path on Host with Perm permission',
    'canUseRFTransmitter/2': "canUseRFTransmitter(Att, RFNode) — attacker can actually use RFNode's RF transmit capability (capability acquired, not just hardware attribute)",
    'canUseRFReceiver/2': "canUseRFReceiver(Att, RFNode) — attacker can use RFNode's RF receive capability",
    'jamUplink/2': 'jamUplink(Att, Comp) — attacker can jam uplink to Comp',
    'jamDownlink/2': "jamDownlink(Att, Comp) — attacker can jam Comp's downlink",
    'jamPNT/2': "jamPNT(Att, Comp) — attacker can jam Comp's PNT reception",
    'spoofRF/2': 'spoofRF(Att, Comp) — attacker can spoof Comp via RF path',
    'spoofInternal/3': 'spoofInternal(Att, SrcComp, DstComp) — attacker can spoof from SrcComp to DstComp via internal bus',
    'spoofPNT/2': 'spoofPNT(Att, Comp) — attacker can inject fake PNT signals to Comp',
    'eavesdropUplink/2': 'eavesdropUplink(Att, Comp) — attacker can eavesdrop on uplink traffic to Comp',
    'eavesdropDownlink/2': "eavesdropDownlink(Att, Comp) — attacker can eavesdrop on Comp's downlink traffic",
    'replayCmd/2': 'replayCmd(Att, Comp) — attacker can replay previously captured command traffic to Comp under accepted uplink conditions',
    'hijackUplink/2': 'hijackUplink(Att, Comp) — attacker can take over or replace legitimate uplink traffic/path to Comp',
    'replayBus/3': 'replayBus(Att, SrcComp, DstComp) — attacker replays previously observed internal-bus traffic from SrcComp toward DstComp',
    'rfExploitPath/2': 'rfExploitPath(Att, Comp) — attacker has a feasible RF-based exploit or attack path to Comp',
    'reconCommsInfo/2': "reconCommsInfo(Att, Sat) — attacker has gathered Sat's communications info (RF links, protocols). Description triggers: link geometry, frequency, framing, protocol parameters, communication configuration, RF link characteristics",
    'compromiseGS/2': 'compromiseGS(Att, GS) — attacker has compromised ground station GS (stronger than groundPresence)',
    'crosslinkHop/2': 'crosslinkHop(RelaySat, TargetSat) — can hop through RelaySat to reach TargetSat via crosslink',
    'satFoothold/2': 'satFoothold(Att, Sat) — attacker has established a foothold on Sat (satellite-level foothold aggregate)',
    'denial/1': 'denial(Target) — Target is completely denied/unavailable',
    'denial/2': 'denial(Target, Host) — denial/disavailability of Target is tagged with containing Host for host-level impact tracking',
    'disruption/1': "disruption(Target) — Target's normal operation is disrupted. Description triggers: consume bandwidth, starve, resource exhaustion, denial of service, crowd out, degrade availability, service disruption",
    'degradation/1': "degradation(Target) — Target's performance/quality is degraded",
    'deception/2': 'deception(Target, DataType) — false/misleading DataType information effect on Target',
    'destruction/1': 'destruction(Target) — Target is destroyed or irreparably damaged',
    'theft/3': 'theft(Att, Sat, DataType) — attacker has stolen DataType data from Sat',
    'persistence/2': 'persistence(Att, Sat) — attacker has achieved persistence on Sat',
    'defenseEvasion/2': 'defenseEvasion(Att, Sat) — attacker has achieved detection/defense evasion on Sat',
    'lateralMovement/3': 'lateralMovement(Att, FromSat, ToSat) — attacker can move laterally from FromSat to ToSat',
    'initialAccess/2': 'initialAccess(Att, Sat) — attacker has achieved initial access to Sat',
    'reconInfo/2': 'reconInfo(Att, Sat) — attacker has gathered general reconnaissance info on Sat (top-level recon state)',
    'resourceReady/1': 'resourceReady(Att) — attacker has prepared required resources/tools',
    'reconDesignInfo/2': "reconDesignInfo(Att, Sat) — attacker has gathered Sat's design info",
    'reconDescriptorInfo/2': "reconDescriptorInfo(Att, Sat) — attacker has gathered Sat's technical descriptor/interface/config info",
    'reconLaunchInfo/2': "reconLaunchInfo(Att, Sat) — attacker has gathered Sat's launch-related info",
    'reconFSWDevInfo/2': "reconFSWDevInfo(Att, Sat) — attacker has gathered Sat's flight software development/deployment info",
    'reconSupplyChainInfo/2': "reconSupplyChainInfo(Att, Sat) — attacker has gathered Sat's supply chain info",
    'reconMissionInfo/2': "reconMissionInfo(Att, Sat) — attacker has gathered Sat's mission info / operational schedule",
    'reconSafeModeInfo/2': "reconSafeModeInfo(Att, Sat) — actor has evidence of Sat's current safe mode",
    'safeModeOpportunity/2': 'safeModeOpportunity(Att, Comp) — attacker can reach Comp over an uplink while aware that its spacecraft is in safe mode',
    'safeModeAbuse/2': 'safeModeAbuse(Att, Comp) — actor can attempt a command over a reachable safe-mode uplink',
    'authenticatedAccess/2': 'authenticatedAccess(Att, Node) — attacker has authenticated access to Node',
    'partnerSiteFoothold/3': 'partnerSiteFoothold(Att, Partner, Sat) — attacker has foothold via Partner site for Sat access',
    'canCaptureUplinkFrames/2': 'canCaptureUplinkFrames(Att, Comp) — attacker can capture uplink frames for Comp (via file/storage access)',
    'modifyOnBoardValues/2': "modifyOnBoardValues(Att, Comp) — attacker can modify Comp's on-board values/state/config",
    'exploitCodeFlaws/2': 'exploitCodeFlaws(Att, Comp) — attacker can exploit code vulnerabilities in Comp',
    'injectMaliciousCode/2': 'injectMaliciousCode(Att, Target) — attacker can implant or deliver malicious code/artifacts into Target',
    'disableEncryption/2': "disableEncryption(Att, Comp) — attacker can disable/bypass Comp's encryption",
    'modifyAuth/2': "modifyAuth(Att, Comp) — attacker can modify Comp's authentication function/policy/data",
    'compromiseBootMem/2': "compromiseBootMem(Att, Target) — attacker can compromise Target's boot memory",
    'exploitHWFW/2': "exploitHWFW(Att, Comp) — attacker can exploit Comp's hardware/firmware attack surface",
    'exploitHWFWDesign/2': "exploitHWFWDesign(Att, Comp) — attacker can exploit Comp's HW/FW design weaknesses",
    'abuseHWCommand/2': "abuseHWCommand(Att, Comp) — attacker can abuse Comp's hardware command path",
    'timeSyncExec/2': 'timeSyncExec(Att, Comp) — attacker can trigger malicious execution on Comp using time-based or time-synchronized conditions',
    'pntGeofence/2': "pntGeofence(Att, Comp) — attacker can manipulate Comp's PNT/geofence behavior",
    'sideChannelAttack/2': 'sideChannelAttack(Att, Comp) — attacker can perform side-channel attack on Comp',
    'sideChannelObservation/3': 'sideChannelObservation(Att, Comp, Kind) — attacker can observe side-channel evidence of kind Kind from Comp (e.g. timing, traffic_pattern)',
    'sideChannelExfil/2': 'sideChannelExfil(Att, Comp) — side-channel-based data exfiltration from Comp',
    'floodCommands/2': 'floodCommands(Att, Comp) — attacker can flood Comp with commands',
    'floodErroneousInput/2': 'floodErroneousInput(Att, Comp) — attacker floods Comp with malformed, noisy, or near-valid input that stresses receive/parse paths',
    'injectErroneousTraffic/2': 'injectErroneousTraffic(Att, Comp) — attacker can inject erroneous or malformed traffic toward Comp',
    'backdoor/2': 'backdoor(Att, Comp) — attacker can install/maintain backdoor on Comp',
    'memoryCrpt/2': "memoryCrpt(Att, Target) — attacker compromises Target's boot/initialization/runtime memory state for persistence or control",
    'groundPresence/2': 'groundPresence(Att, GS) — attacker has established presence/foothold at GS (weaker than compromiseGS)',
    'replaceCryptoKeys/2': "replaceCryptoKeys(Att, Comp) — attacker can replace Comp's cryptographic keys",
    'credentialPersist/2': 'credentialPersist(Att, Node) — attacker maintains persistent credential foothold on Node',
    'disableFaultMgmt/2': "disableFaultMgmt(Att, Target) — attacker can disable Target's fault management",
    'inhibitGS/2': 'inhibitGS(Att, GS) — attacker can inhibit/impair ground station GS functionality',
    'jamLinkSignal/2': "jamLinkSignal(Att, Comp) — attacker can jam Comp's communication signal/path (aggregate over uplink/downlink/PNT jamming)",
    'inhibitSC/2': "inhibitSC(Att, Comp) — attacker can inhibit Comp or its spacecraft's functionality",
    'obfuscateValues/2': "obfuscateValues(Att, Comp) — attacker can obfuscate Comp's values/state/telemetry",
    'masquerade/2': 'masquerade(Att, Comp) — attacker can masquerade as Comp or its legitimate entity',
    'modifyWhitelist/2': "modifyWhitelist(Att, Comp) — attacker can modify Comp's process whitelist",
    'rootkitEvasion/2': 'rootkitEvasion(Att, Comp) — attacker can deploy rootkit-level stealth on Comp',
    'bootkitEvasion/2': 'bootkitEvasion(Att, Comp) — attacker can deploy boot-stage stealth on Comp',
    'overflowAuditLog/2': "overflowAuditLog(Att, Comp) — attacker can overflow Comp's audit log to impair detection",
    'credentialEvasion/2': 'credentialEvasion(Att, Node) — attacker uses credentials to masquerade as legitimate user, evading detection',
    'componentCollusion/2': 'componentCollusion(Att, Sat) — attack effect achieved through collusion of multiple components in Sat',
    'componentCollusion/3': 'componentCollusion(Att, Comp1, Comp2) — attacker exploits cooperative/cascading behavior of Comp1 and Comp2',
    'hostedPayloadLM/3': 'hostedPayloadLM(Att, Payload, Target) — lateral movement from hosted Payload to Target',
    'busSegregationExploit/3': 'busSegregationExploit(Att, SrcComp, DstComp) — exploiting bus segregation weakness to move from SrcComp to DstComp',
    'virtEscape/3': 'virtEscape(Att, SrcComp, DstComp) — attacker pivots from SrcComp across a virtualization/isolation boundary into DstComp',
    'credentialTraversal/3': 'credentialTraversal(Att, SrcNode, DstNode) — attacker reuses valid credentials over approved interfaces to traverse from SrcNode to DstNode',
    'launchVehicleLM/2': 'launchVehicleLM(Att, Sat) — attacker can move laterally to or through Sat via the launch-vehicle interface',
    'launchVehicleOpportunity/2': "launchVehicleOpportunity(Att, Sat) — attacker has identified a viable access/pivot opportunity across Sat's launch-vehicle interface",
    'replayExfil/2': 'replayExfil(Att, Sat) — attacker can cause or use replay-induced transmissions to exfiltrate data from Sat',
    'replayExfilPath/3': 'replayExfilPath(Att, UComp, DComp) — replay on UComp causes data return path captured via DComp downlink. Description triggers: replay causes data return, command replay exfiltration, replay induced downlink',
    'uplinkExfil/2': 'uplinkExfil(Att, Comp) — data exfiltration via uplink path',
    'downlinkExfil/2': 'downlinkExfil(Att, Comp) — data exfiltration via downlink path',
    'oobCommsExfil/2': 'oobCommsExfil(Att, Sat) — attacker can exfiltrate data from Sat over a secondary, contingency, or out-of-band communications path',
    'modifyCommsConfig/2': "modifyCommsConfig(Att, Comp) — attacker can modify Comp's communication configuration",
    'compromisedGSExfil/2': 'compromisedGSExfil(Att, Sat) — data exfiltration from Sat via compromised ground station',
    'devSiteExfil/2': 'devSiteExfil(Att, Comp) — developer or supply-chain site compromise implants or stages an exfiltration mechanism in component Comp',
    'partnerSiteExfil/2': 'partnerSiteExfil(Att, Sat) — data exfiltration via partner site',
    'payloadCommsExfil/2': "payloadCommsExfil(Att, Payload) — data exfiltration via payload's independent communication channel",
    'reconRFLinkInfo/2': "reconRFLinkInfo(Att, Sat) — attacker has gathered Sat's RF link info",
    'reconCommandingInfo/2': "reconCommandingInfo(Att, Sat) — attacker has gathered Sat's command structure/timing/auth info. Description triggers: acceptance conditions, timetags, counters, command timing, command authentication, interlocks, command format",
    'reconMissionChannelInfo/2': "reconMissionChannelInfo(Att, Sat) — attacker has gathered Sat's mission channel info",
    'credentialExposure/2': "credentialExposure(Att, Node) — attacker can expose/obtain Node's credentials",
    'stagedDelivery/2': 'stagedDelivery(Att, Target) — attacker has prepared a delivery path/channel to Target',
    'stagedPayload/2': 'stagedPayload(Att, Target) — attacker has staged a payload/artifact ready to be delivered to Target',
    'obtainedExploit/2': 'obtainedExploit(Att, Comp) — attacker has obtained an exploit suitable for Comp',
    'obtainedPayload/2': 'obtainedPayload(Att, Comp) — attacker has obtained a malicious payload/artifact suitable for Comp',
    'obtainedCryptoMaterial/2': 'obtainedCryptoMaterial(Att, Node) — attacker has obtained cryptographic material (keys, auth tokens) for Node',
    'compromiseSDR/2': 'compromiseSDR(Att, Comp) — attacker has compromised SDR component Comp',
    'compLinkCapable/6': 'compLinkCapable(SrcComp, SrcHost, DstComp, DstHost, Dir, Quality) — component-level link feasibility (component-level version of linkCapable)',
    'backupChannelOpportunity/3': "backupChannelOpportunity(Att, Sat, Kind) — attacker has identified a viable abuse opportunity in Sat's backup channel/path Kind",
    'gsUpdateOpportunity/2': 'gsUpdateOpportunity(Att, Sat) — opportunity to attack Sat via ground station update path',
    'validGSCommandOpportunity/2': 'validGSCommandOpportunity(Att, Sat) — opportunity to use valid GS command path to Sat',
    'rogueRFOpportunity/2': 'rogueRFOpportunity(Att, Sat) — opportunity to access Sat as unauthorized RF entity',
    'supplyChainOpportunity/2': 'supplyChainOpportunity(Att, Sat) — attacker has identified a viable supply-chain insertion or compromise path to Sat',
    'payloadAccessOpportunity/2': 'payloadAccessOpportunity(Att, Payload) — attacker has a viable command/upload/state-modification path to hosted Payload',
    'trustedPathOpportunity/2': 'trustedPathOpportunity(Att, Sat) — attacker has identified a viable trusted-partner or trusted-operations path into Sat',
    'hostSpacecraftOpportunity/2': 'hostSpacecraftOpportunity(Att, HostSat) — attacker has a viable exploit path into HostSat that can be used to reach hosted-payload or host-side functions',
    'manipulateSDAData/2': 'manipulateSDAData(Att, Sat) — attacker can manipulate space-domain-awareness/tracking/observational data associated with Sat',
}


# Easily confused predicate relationships
RELATION_NOTES = """
## Easily confused predicate relationships

### linkCapable vs compLinkCapable
- linkCapable: host/node-level link feasibility
- compLinkCapable: component-level link feasibility

### hasRFTransmitter/hasRFReceiver vs canUseRFTransmitter/canUseRFReceiver
- hasRF...: hardware attribute — the device HAS the capability
- canUseRF...: attacker state — the attacker CAN USE the capability

### safeModeOpportunity / safeModeAbuse
- safeModeOpportunity: opportunity opens
- safeModeAbuse: a command attempt is possible

### compromiseGS / groundPresence
- groundPresence: foothold/presence at ground station (weaker)
- compromiseGS: full compromise of ground station (stronger)
""".strip()


CAPABILITY_FAMILIES: dict[str, set[str]] = {
    "rf_command_delivery": {"replayCmd", "hijackUplink", "spoofRF"},
    "bus_internal_delivery": {"replayBus", "spoofInternal"},
    "recon_comms_family": {"reconCommsInfo", "reconRFLinkInfo", "reconMissionChannelInfo"},
    "safe_mode_attack": {"safeModeAbuse"},
    "exfil_path": {"replayExfil", "replayExfilPath", "sideChannelExfil",
                   "uplinkExfil", "downlinkExfil", "oobCommsExfil"},
    "credential_ops": {"credentialPersist", "credentialExposure",
                       "credentialEvasion", "credentialTraversal"},
    "jam_family": {"jamUplink", "jamDownlink", "jamPNT", "jamLinkSignal"},
}


V2_INPUTS = {
    "asset/2": "Asset identifier and its kind.",
    "componentOf/2": "Unit or mounted instrument and its containing asset.",
    "role/2": "Role assigned to a unit.",
    "func/2": "Function implemented by a unit.",
    "flow/3": "Flow identifier, source, and destination, in that order.",
    "flowKind/2": "Classification of a flow.",
    "carries/2": "Data kind carried by a flow or computed route reference.",
    "flowProtection/3": "Recorded state of a protection feature on a flow.",
    "stores/3": "Store, kind of data, and the subject of the data.",
    "publiclyAvailable/2": "Kind of information publicly available about a subject.",
    "records/3": "Store, recorded flow, and the kind of data recorded.",
    "hasInterface/2": "Interface kind exposed by a unit.",
    "authProcessorFor/2": "Authentication processor associated with a flow.",
    "groundRole/3": "Ground station, spacecraft served, and assigned role.",
    "operatedBy/2": "Unit and responsible operator.",
    "toolTargetRole/2": "Role for which a resource is applicable.",
    "credentialScope/3": "Resource, service, and scope of credential use.",
    "serviceRightScope/3": "Resource, service provider, and permitted use.",
    "initialControl/2": "Resource and resource type selected as a starting assumption.",
    "procurementOption/3": "Resource, provider, and type available for procurement.",
    "entryPoint/1": "Entry selected in the scenario.",
    "initialMode/2": "Spacecraft mode at the start of the scenario.",
    "safeCallable/2": "Action available on a unit in safe mode.",
    "safeModeFeature/2": "Safe-mode feature of a subject.",
    "scenarioEvent/2": "Event selected for a scenario target.",
    "link/4": "Computed link endpoints, flow or route reference, and capability.",
    "physicalOpportunity/3": "Computed physical opportunity by resource, target, and kind.",
}


def get_all_descriptions(parsed: ParsedRulesFile | None = None) -> dict[str, str]:
    """Return all predicate descriptions as a single dict."""
    if parsed is None:
        parsed = RulesParser().parse()
    labels = {}
    for rule in parsed.rules:
        labels.setdefault(f"{rule.head_predicate}/{len(rule.head_args)}", rule.rule_desc_text)
    legacy = parsed.source_path == LEGACY_RULES
    v2 = parsed.is_v2
    descriptions = {}
    for pred in (*parsed.primitives, *parsed.derived):
        key = f"{pred.name}/{pred.arity}"
        if legacy:
            source = PRIMITIVE_DESCRIPTIONS if pred.kind == "primitive" else DERIVED_DESCRIPTIONS
            if key in source:
                descriptions[key] = source[key]
                continue
        declaration = f"{pred.name}({', '.join(pred.arguments)})"
        note = V2_INPUTS.get(key, "") if v2 and pred.kind == "primitive" else ""
        if pred.kind == "derived" and key in labels:
            note = f"Example rule label: {labels[key]}"
        descriptions[key] = f"{declaration} — {note}" if note else declaration
    return descriptions


def _split_camel(name: str) -> list[str]:
    "SPARTA updater helper"
    import re
    tokens = re.sub(r'([a-z])([A-Z])', r'\1 \2', name).lower().split()
    return [t for t in tokens if len(t) >= 3]


def families_for(parsed: ParsedRulesFile) -> dict[str, set[str]]:
    names = {p.name for p in parsed.derived}
    return {key: members & names for key, members in CAPABILITY_FAMILIES.items()
            if members & names}


def get_predicate_keywords(descriptions: dict[str, str] | None = None) -> dict[str, set[str]]:
    import re
    from .config import CROSS_REF_STOPWORDS

    result: dict[str, set[str]] = {}
    for key, desc_text in (get_all_descriptions() if descriptions is None else descriptions).items():
        name = key.split("/")[0]
        kws = set(_split_camel(name))
        for w in re.findall(r'[A-Za-z]+', desc_text):
            w_lower = w.lower()
            if len(w_lower) >= 3 and w_lower not in CROSS_REF_STOPWORDS:
                kws.add(w_lower)
        result.setdefault(name, set()).update(kws)
    return result


def format_for_prompt(parsed: ParsedRulesFile | None = None) -> str:
    """Generate predicate description text for insertion into system prompts."""
    if parsed is None:
        parsed = RulesParser().parse()
    descriptions = get_all_descriptions(parsed)
    lines = []
    for heading, declarations in (("Primitive", parsed.primitives), ("Derived", parsed.derived)):
        lines.append(f"[{heading} predicates]")
        for pred in declarations:
            key = f"{pred.name}/{pred.arity}"
            lines.append(f"  {key}  {descriptions[key]}")
    if parsed.source_path == LEGACY_RULES:
        lines.extend(("", RELATION_NOTES))
    return "\n".join(lines)
