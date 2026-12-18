"""Hand-authored semantic scenarios, including counterfactual input ablations.

Positive scenarios start at primitive facts and run the complete production rules.
The original audit cases deliberately seed intermediate predicates to isolate the
reported unsafe bridges; they remain labelled separately in verification output.
"""
from __future__ import annotations
import json
from pathlib import Path

def scenarios(root: Path):
    cases=[]
    def case(name,facts,yes=(),no=(),kind='integration'):
        cases.append(dict(id=name,facts=list(dict.fromkeys(['attacker(a)',*facts])),yes=list(yes),no=list(no),kind=kind))
    def ablate(name,facts,positive,required,**kwargs):
        case(name,facts,yes=positive,**kwargs)
        for i,fact in enumerate(required):
            case(f'{name}_missing_{i+1}',[f for f in facts if f!=fact],no=positive,kind='ablation')
    old=json.loads((root/'docs/rule-audit-2026-11-05/evidence/counterexamples.json').read_text(encoding='utf-8'))
    native_vectors = {
        'data_export': ('collect', 'unauthorized_data_returned_to_caller'),
        'pointing': ('disable', 'essential_mission_function_unavailable'),
        'fault_response': ('subvert', 'disruption'),
        'tasking': ('seize', 'attacker_directed_payload_operation'),
        'relay': ('pivot', None),
    }
    for function, (vector, effect) in native_vectors.items():
        inventory = f'onboardFunction(sat,unit,{function})'
        access = f'operationAccess(a,unit,{function})'
        action = 'injectTaskingRequest(a,unit)' if function == 'tasking' else access
        evidence = (f'effectCondition(unit,{function},{effect})' if effect
                    else 'crosslinkHopComp(a,unit,sat,peer,other_sat)')
        required = [inventory, action, evidence]
        result = f'impact(sat,{vector})'
        ablate(f'imp_native_{function}', required,
               [result, f'nativeFunctionImpact(a,sat,unit,{function},{vector})'], required)
        case(f'imp_native_{function}_other_provider',
             [f'onboardFunction(sat,other_unit,{function})', action, evidence], no=[result])
    case('imp_native_relay_same_satellite',
         ['onboardFunction(sat,unit,relay)', 'operationAccess(a,unit,relay)',
          'crosslinkHopComp(a,unit,sat,peer,sat)'], no=['impact(sat,pivot)'])
    for c in old:case('audit_'+c['id'],c['facts'],no=[c['query']],kind='audit_counterexample')

    design_facets = ('software_design', 'firmware', 'crypto', 'data_bus', 'thermal',
                     'maneuver_control', 'payload', 'power', 'fault_management')
    case('rec_public_design', [f'reconSourceAvailable(sat,open_source,{f})' for f in design_facets],
         yes=[f'reconDesignFacet(a,sat,{f})' for f in design_facets],
         no=['reconDescriptorInfo(a,sat)', 'reconCommsInfo(a,sat)', 'reconFSWDevInfo(a,sat)'])

    case('rec_launch_public', ['reconSourceAvailable(sat,open_source,launch_info)'],
         yes=['reconLaunchInfo(a,sat)'],
         no=['reconLaunchInfo(a,other_sat)', 'reconLaunchInfo(other_actor,sat)'])
    case('rec_launch_unrelated_evidence', ['osintAvailable(sat)',
         'reconSourceAvailable(sat,ground_archive,launch_info)', 'reconSourceAvailable(sat,open_source,mission)'],
         no=['reconSupplyChainInfo(a,sat)', 'reconLaunchInfo(a,sat)'])

    supply_access = 'supplyChainAccess(a,sat)'
    supply_result = ['reconSupplyChainInfo(a,sat)']
    for facet in ('hardware_supply_chain', 'software_supply_chain'):
        records = f'reconSourceAvailable(sat,supply_chain,{facet})'
        ablate(f'rec_{facet}', [supply_access, records], supply_result, [supply_access, records])
    affected = ['componentOf(part,sat)', 'vulExists(part,v1,service,localExploit,availabilityLoss)']
    ablate('rec_supply_known_vulnerability', [supply_access, *affected], supply_result, [supply_access, *affected])
    case('rec_supply_public_relationships', ['reconSourceAvailable(sat,open_source,business_relationships)'],
         yes=supply_result, no=['reconSupplyChainInfo(a,other_sat)', 'reconSupplyChainInfo(other_actor,sat)'])
    case('rec_supply_scope', [supply_access, 'supplyChainAccess(other_actor,sat)',
         'reconSourceAvailable(other_sat,supply_chain,hardware_supply_chain)',
         'reconSourceAvailable(sat,open_source,software_supply_chain)',
         'reconSourceAvailable(sat,supply_chain,business_relationships)',
         'componentOf(part,other_sat)', affected[1]], no=supply_result)
    case('rec_supply_actor_scope', ['supplyChainAccess(other_actor,sat)',
         'reconSourceAvailable(sat,supply_chain,hardware_supply_chain)'], no=supply_result)

    mission_results = {'mission_conops': 'reconMissionInfo',
                       'mission_constraints': 'reconOperationalConstraints',
                       'mission_workload_schedule': 'reconTimingWindow'}
    for facet, result in mission_results.items():
        case(f'rec_public_{facet}', [f'reconSourceAvailable(sat,open_source,{facet})'],
             yes=[f'{result}(a,sat)'],
             no=[f'{p}(a,sat)' for p in mission_results.values() if p != result] +
                [f'{result}(a,other_sat)', f'{result}(other_actor,sat)'])
    case('rec_mission_wrong_source', [f'reconSourceAvailable(sat,ground_archive,{f})' for f in mission_results],
         no=[f'{p}(a,sat)' for p in mission_results.values()])
    case('rec_mission_constraints_without_schedule',
         ['reconSourceAvailable(sat,open_source,mission_constraints)', 'reconSourceAvailable(sat,open_source,command)'],
         yes=['reconOperationalConstraints(a,sat)', 'reconCommandingInfo(a,sat)'], no=['reconTimingWindow(a,sat)'])

    descriptors = ('descriptor_identifiers', 'descriptor_organization', 'descriptor_operations')
    for facet in descriptors:
        case(f'rec_{facet}', [f'reconSourceAvailable(sat,open_source,{facet})'],
             yes=[f'reconDescriptorFacet(a,sat,{facet})', 'reconDescriptorInfo(a,sat)'],
             no=[f'reconDescriptorFacet(a,sat,{other})' for other in descriptors if other != facet] +
                [f'reconDesignFacet(a,sat,{facet})', 'reconCommsInfo(a,sat)', 'reconDescriptorInfo(a,other_sat)'])

    case('rec_public_mission', ['reconSourceAvailable(sat,open_source,mission)'],
         yes=['reconMissionChannelInfo(a,sat)', 'reconCommsInfo(a,sat)'],
         no=['reconMissionChannelInfo(a,other_sat)', 'reconDesignFacet(a,sat,mission)'])
    case('rec_unrelated_evidence', ['osintAvailable(sat)', 'reconSourceAvailable(sat,downlink_telemetry,firmware)',
         'reconSourceAvailable(sat,ground_archive,descriptor_identifiers)', 'reconSourceAvailable(sat,ground_archive,mission)',
         'compromiseGS(a,gs)', 'compLink(gs,sat)'],
         no=['reconDesignFacet(a,sat,firmware)', 'reconDescriptorInfo(a,sat)', 'reconMissionChannelInfo(a,sat)',
             'reconCommsInfo(a,sat)'])
    observation = ['eavesdropDownlink(a,tx)', 'componentOf(tx,sat)']
    case('rec_shared_downlink', [*observation, 'componentRole(other_tx,dedicated_mission_downlink)',
         'componentOf(other_tx,sat)'], yes=['reconInfo(a,sat)'],
         no=['reconMissionChannelInfo(a,sat)', 'reconCommsInfo(a,sat)'], kind='isolated_observation')
    case('rec_dedicated_downlink', [*observation, 'componentRole(tx,dedicated_mission_downlink)'],
         yes=['reconMissionChannelInfo(a,sat)', 'reconCommsInfo(a,sat)'],
         no=['reconMissionChannelInfo(other_actor,sat)', 'reconMissionChannelInfo(a,other_sat)'], kind='isolated_observation')

    commanding = ['reconCommandingInfo(a,sat)', 'reconCommsInfo(a,sat)']
    case('rec_command_public', ['reconSourceAvailable(sat,open_source,command)'],
         yes=commanding, no=['reconCommandingInfo(a,other_sat)', 'reconInfo(a,sat)'])
    ground_records = ['compromiseGS(a,gs)', 'compLink(gs,sat)', 'readableArtifact(a,gs,logfile)']
    conops_record = 'dataArtifact(gs,logfile,sat,mission_conops)'
    per_conops = [*ground_records, 'credentialReusable(gs)', conops_record]
    ablate('per_ground_conops', per_conops, ['reconMissionInfo(a,sat)'], per_conops, kind='isolated_observation')
    case('per_ground_conops_wrong_station',
         ['groundPresence(a,other_gs)', 'compLink(other_gs,sat)', *ground_records, conops_record,
          'reconSourceAvailable(sat,ground_archive,mission_conops)'],
         no=['reconMissionInfo(a,sat)'], kind='isolated_observation')
    case('rec_command_ground', [*ground_records, 'dataArtifact(gs,logfile,sat,command_details)'],
         yes=commanding, no=['reconCommandingInfo(a,other_sat)', 'reconCommandingInfo(other_actor,sat)'],
         kind='isolated_observation')
    case('rec_command_mismatched_ground_records', [*ground_records, 'groundPresence(a,gs)',
         'reconSourceAvailable(sat,ground_archive,command)', 'dataArtifact(gs,logfile,sat,status_data)',
         'dataArtifact(gs,other_file,sat,command_details)', 'dataArtifact(gs,logfile,other_sat,command_details)'],
         no=commanding, kind='isolated_observation')
    case('rec_command_uplink', ['eavesdropUplink(a,radio)', 'componentOf(radio,sat)'],
         yes=[*commanding, 'reconInfo(a,sat)', 'uplinkExfil(a,radio)'],
         no=['reconCommandingInfo(a,other_sat)', 'reconCommandingInfo(other_actor,sat)'], kind='isolated_observation')
    case('rec_command_unassigned_uplink', ['eavesdropUplink(a,radio)', 'componentOf(other_radio,sat)'],
         no=[*commanding, 'reconInfo(a,sat)', 'uplinkExfil(a,radio)'], kind='isolated_observation')

    account = 'hostAccount(gs,acct_ops)'
    exposed = 'credentialExposure(a,gs)'
    held = 'hasValidCredential(a,gs)'
    for identity in ('root', 'acct_ops'):
        case(f'rec_account_execution_{identity}', [account, f'initialExecution(a,gs,{identity})'],
             yes=[exposed], no=[held, 'credentialExposure(other_actor,gs)'])
    case('rec_account_scope', [account, 'initialExecution(a,gs,operator)', 'initialExecution(a,gs,acct_other)',
         'initialExecution(a,other_host,root)', 'initialExecution(a,other_host,acct_ops)'],
         no=[exposed, 'credentialExposure(a,other_host)'])
    case('rec_account_grant_only', [account, 'credentialGrant(a,gs,console,operator)'],
         yes=[held], no=[exposed])
    case('rec_account_file_only', [account, 'initialExecution(a,archive,reader)',
         'localFileProtection(archive,reader,read,record)', 'credentialArtifact(archive,record,gs,console,operator)'],
         yes=['readableArtifact(a,archive,record)'], no=[exposed, held])

    rf_info = 'reconRFLinkInfo(a,sat)'
    observed_rf = 'reconCommsFacet(a,sat,observed_rf_link)'
    for facet in ('rf_equipment', 'rf_link'):
        case(f'rec_public_{facet}', [f'reconSourceAvailable(sat,open_source,{facet})'],
             yes=[rf_info, f'reconCommsFacet(a,sat,{facet})', 'reconCommsInfo(a,sat)'],
             no=[observed_rf, 'reconRFLinkInfo(a,other_sat)', 'reconInfo(a,sat)'])
    case('rec_rf_source_without_observation',
         ['reconSourceAvailable(sat,ground_archive,rf_equipment)', 'reconSourceAvailable(sat,downlink_telemetry,rf_link)',
          'reconSourceAvailable(sat,open_source,observed_rf_link)', 'osintAvailable(sat)'],
         no=[rf_info, observed_rf, 'reconCommsInfo(a,sat)'])

    observed_results = [observed_rf, rf_info, 'reconInfo(a,sat)', 'reconCommsInfo(a,sat)']
    unrelated_results = ['reconRFLinkInfo(other_actor,sat)', 'reconRFLinkInfo(a,other_sat)',
                         'reconCommandingInfo(a,sat)', 'reconMissionChannelInfo(a,sat)']
    uplink = ['componentOf(radio,sat)', 'spaceProtocolInfo(radio,uplink,svc,ccsds_tc,encrypted)']
    case('rec_rf_uplink_metadata', [*uplink, 'canCaptureUplinkFrames(a,radio)'],
         yes=observed_results, no=[*unrelated_results, 'eavesdropUplink(a,radio)'], kind='isolated_observation')
    case('rec_rf_unobserved_uplink', [*uplink, 'canCaptureUplinkFrames(a,other_radio)'],
         no=[rf_info, observed_rf], kind='isolated_observation')
    downlink = ['componentOf(radio,sat)', 'spaceProtocolInfo(radio,downlink,svc,ccsds_tm,encrypted)',
                'compLinkCapable(radio,sat,rx,station,downlink,frame)']
    case('rec_rf_downlink_metadata', [*downlink, 'canUseRFReceiver(a,rx)'],
         yes=observed_results, no=[*unrelated_results, 'eavesdropDownlink(a,radio)'], kind='isolated_observation')
    case('rec_rf_unobserved_downlink', [*downlink, 'canUseRFReceiver(a,other_rx)'],
         no=[rf_info, observed_rf], kind='isolated_observation')
    case('rec_rf_active_scan', ['componentOf(radio,sat)', 'activeScanRF(a,radio)'],
         yes=[rf_info], no=[observed_rf, 'reconInfo(a,sat)', 'reconCommsInfo(a,sat)'], kind='isolated_observation')

    fsw_facets = ('fsw_dev_environment', 'fsw_security_testing_tools')
    project_read = ['initialExecution(a,dev,reader)', 'localFileProtection(dev,reader,read,project_records)']
    for facet in fsw_facets:
        yes = [f'reconFSWDevFacet(a,sat,{facet})', 'reconFSWDevInfo(a,sat)']
        no = [f'reconFSWDevFacet(a,sat,{other})' for other in fsw_facets if other != facet]
        no += ['reconFSWDevInfo(a,other_sat)', 'reconFSWDevInfo(other_actor,sat)']
        case('rec_public_'+facet, [f'reconSourceAvailable(sat,open_source,{facet})'], yes=yes, no=no)
        case('rec_stored_'+facet, [*project_read, f'dataArtifact(dev,project_records,sat,{facet})'], yes=yes, no=no)
    case('rec_fsw_shared_store', [*project_read, *[f'dataArtifact(dev,project_records,sat,{f})' for f in fsw_facets]],
         yes=[f'reconFSWDevFacet(a,sat,{f})' for f in fsw_facets])
    case('rec_fsw_unrelated_evidence', [*project_read, 'reconSourceAvailable(sat,private,fsw_dev_environment)',
         'dataArtifact(dev,restricted,sat,fsw_dev_environment)', 'dataArtifact(other_host,project_records,sat,fsw_security_testing_tools)',
         'dataArtifact(dev,project_records,sat,status_data)'], no=['reconFSWDevInfo(a,sat)'])

    # F01/F06: actual input route, service identity, privilege and partition crossing.
    service=['vulExists(dst,cve,parser,remoteExploit,execCode)','networkServiceInfo(dst,parser,tcp,443,user)','attackerLocated(a)','hacl(a,dst,tcp,443)','componentRole(dst,cots_foss)']
    ablate('remote_service_execution',service,['execCode(dst,user)'],[service[0],service[3]])
    case('unrelated_reachable_service',[*service[:1],'networkServiceInfo(dst,other,tcp,443,user)',*service[2:]],no=['execCode(dst,user)'])
    bus=['initialExecution(a,src,user)','componentOf(src,sat)','componentOf(dst,sat)','internalBusConnection(src,dst,can)','flatBusArchitecture(sat)',
         'networkServiceInfo(dst,bus_parser,bus,0,firmware)','vulExists(dst,bug,bus_parser,remoteExploit,execCode)']
    ablate('bus_then_actual_rce',bus,['execCode(dst,firmware)'],[bus[-1],bus[-2],bus[3]])
    case('flat_bus_reach_only',bus[:-1],yes=['netAccess(dst,bus,0)'],no=['execCode(dst,user)','execCode(dst,firmware)'])
    vm=['initialExecution(a,guest,user)','componentOf(guest,sat)','componentOf(host,sat)','hasVirtualizationBoundary(guest)','internalBusConnection(guest,host,ipc)','virtualizationWeakness(guest,host)']
    ablate('partition_escape',vm,['virtEscape(a,guest,host)'],[vm[-1],vm[0]])

    auth=['attackerLocated(a)','hacl(a,src,tcp,22)','networkServiceInfo(src,ssh,tcp,22,user)','credentialGrant(a,src,ssh,user)',
          'hacl(src,dst,tcp,443)','networkServiceInfo(dst,console,tcp,443,operator)','credentialGrant(a,dst,console,operator)']
    ablate('credential_traversal',auth,['authenticatedAccess(a,dst)','lateralMovement(a,src,dst)'],[auth[-1],auth[4]])
    case('credential_wrong_service',[*auth[:-1],'credentialGrant(a,dst,unrelated,operator)'],no=['authenticatedAccess(a,dst)'])

    # F04: file permission -> exact artifact -> scoped credential/key -> intended use.
    readable=['initialExecution(a,gs,user)','localFileProtection(gs,user,read,keys)','localFileProtection(gs,user,read,readme)']
    key=readable+['keyArtifact(gs,keys,radio,uplink,ccsds_tc,command_auth)']
    ablate('scoped_key_artifact',key,['keyCapability(a,radio,uplink,ccsds_tc,command_auth)','obtainedCryptoMaterial(a,radio)'],[key[-1],key[1]])
    case('key_is_not_login',key,no=['hasValidCredential(a,radio)','authenticatedAccess(a,radio)','keyCapability(a,other,uplink,ccsds_tc,command_auth)'])
    filecred=readable+['credentialArtifact(gs,keys,target,console,viewer)','attackerLocated(a)','hacl(a,target,tcp,443)','networkServiceInfo(target,console,tcp,443,admin)','localFileProtection(target,admin,write,policy)','localFileProtection(target,viewer,read,status)']
    case('credential_role_file_scope',filecred,yes=['authenticatedAccess(a,target)','serviceFileAccess(a,target,read,status)'],no=['serviceFileAccess(a,target,write,policy)'])

    # F03/F07/F09/F10: actual radio roles and accepted, identified command semantics.
    radio=['componentOf(tx,a)','hasRFTransmitter(tx)','componentOf(rx,a)','hasRFReceiver(rx)',
           'componentOf(radio,sat)','hasRFTransmitter(radio)','hasRFReceiver(radio)','linkCapable(a,sat,uplink,frame)','linkCapable(sat,a,downlink,frame)',
           'spaceProtocolInfo(radio,uplink,tc,ccsds_tc,secure)','spaceProtocolInfo(radio,downlink,tm,ccsds_tm,plain)',
           'protocolAuthService(radio,uplink,ccsds_tc,enabled)','protocolConfService(radio,uplink,ccsds_tc,disabled)',
           'protocolConfService(radio,downlink,ccsds_tm,disabled)','reconSourceAvailable(sat,open_source,rf_link)','reconSourceAvailable(sat,open_source,command)']
    case('authenticated_plaintext_no_forgery',radio,no=['spoofRF(a,radio)'])
    ablate('authenticated_forgery_with_scoped_key',radio+['keyGrant(a,radio,uplink,ccsds_tc,command_auth)'],['spoofRF(a,radio)'],['keyGrant(a,radio,uplink,ccsds_tc,command_auth)'])
    case('decrypt_key_cannot_authenticate',radio+['keyGrant(a,radio,uplink,ccsds_tc,decrypt)'],no=['spoofRF(a,radio)'])
    replay=radio+['protocolAntiReplay(radio,uplink,ccsds_tc,weak)','linkPrecedes(sat,a,downlink,frame,a,sat,uplink,frame)',
                  'commandEchoOnDownlink(radio,set_table)','commandDefinition(radio,set_table,modify_values)',
                  'replayContextAllowed(radio,set_table)','modifiableOnBoardValues(radio)']
    ablate('authenticated_replay_changes_only_its_value',replay,['replayCmd(a,radio)','modifyOnBoardValues(a,radio)'],[replay[-6],replay[-5],replay[-4],replay[-2]])
    case('replay_unknown_command_effect',[f for f in replay if not f.startswith('commandDefinition')],yes=['replayCmd(a,radio)'],no=['modifyOnBoardValues(a,radio)'])
    case('replay_noop_does_not_write',[f.replace('commandDefinition(radio,set_table,modify_values)','commandDefinition(radio,set_table,query_status)') for f in replay],yes=['replayCmd(a,radio)'],no=['modifyOnBoardValues(a,radio)','floodCommands(a,radio)','degradation(radio)'])
    case('protected_replay_rejected',[f.replace('protocolAntiReplay(radio,uplink,ccsds_tc,weak)','protocolAntiReplay(radio,uplink,ccsds_tc,enabled)') for f in replay],no=['replayCmd(a,radio)','modifyOnBoardValues(a,radio)'])
    case('replay_expired_context',[f for f in replay if not f.startswith('replayContextAllowed')],no=['replayCmd(a,radio)'])
    case('receiver_cannot_transmit',[f for f in radio if f!='hasRFTransmitter(tx)']+['hasRFReceiver(tx)'],no=['compLinkCapable(tx,a,radio,sat,uplink,frame)'])
    case('transmitter_cannot_receive',[f for f in radio if f!='hasRFReceiver(rx)']+['hasRFTransmitter(rx)'],no=['compLinkCapable(radio,sat,rx,a,downlink,frame)'])
    spacecraft=['satellite(sat)','operatingMode(sat,safe)']
    notice='reconSourceAvailable(sat,open_source,safe_mode)'
    ttc='componentRole(radio,ttc)'
    observed='eavesdropDownlink(a,radio)'
    observation=['componentOf(radio,sat)',ttc,observed]
    ablate('rec_safe_mode_ttc', spacecraft+observation, ['reconSafeModeInfo(a,sat)'],
           spacecraft+observation, kind='isolated_state_contract')
    ablate('rec_safe_mode_notice', spacecraft+[notice], ['reconSafeModeInfo(a,sat)'], spacecraft+[notice])
    case('rec_safe_mode_component_only',
         ['satellite(sat)','operatingMode(sat,nominal)','operatingMode(radio,safe)',notice,
          'reconSourceAvailable(radio,open_source,safe_mode)',*observation],
         no=['reconSafeModeInfo(a,sat)','reconSafeModeInfo(a,radio)'])
    case('rec_safe_mode_unrelated_sources', spacecraft+['satellite(other)','componentOf(radio,other)',ttc,observed,
         'reconSourceAvailable(sat,archive,safe_mode)','reconSourceAvailable(other,open_source,safe_mode)'],
         no=['reconSafeModeInfo(a,sat)','reconSafeModeInfo(a,other)'])
    case('rec_test_mode_with_notice', ['satellite(sat)','operatingMode(sat,test)',notice], no=['reconSafeModeInfo(a,sat)'])
    ia_uplink = ['componentOf(tx,a)', 'hasRFTransmitter(tx)', 'componentOf(radio,sat)',
                 'hasRFReceiver(radio)', 'linkCapable(a,sat,uplink,frame)']
    opportunity = ['safeModeOpportunity(a,radio)']
    ablate('ia_safe_mode_uplink', [*spacecraft, notice, *ia_uplink], opportunity,
           [notice, 'componentOf(tx,a)', 'linkCapable(a,sat,uplink,frame)'])
    case('ia_safe_mode_uplink_only', [*spacecraft, notice, *ia_uplink],
         no=['safeModeAbuse(a,radio)', 'initialAccess(a,sat)'])
    case('ia_safe_mode_other_satellite', [*spacecraft, notice, 'componentOf(tx,a)',
         'hasRFTransmitter(tx)', 'componentOf(radio,other_sat)', 'hasRFReceiver(radio)',
         'linkCapable(a,other_sat,uplink,frame)'], no=opportunity)
    attempt = 'safeModeAbuse(a,radio)'
    mode = 'operatingMode(sat,safe)'
    protocol = 'spaceProtocolInfo(radio,uplink,tc,ccsds_tc,secure)'
    uplink_attempt = [mode, *ia_uplink, protocol]
    ablate('ex_safe_mode_command_uplink', uplink_attempt, [attempt],
           [mode, 'componentOf(tx,a)', 'linkCapable(a,sat,uplink,frame)', protocol])
    case('ex_safe_mode_telemetry_protocol', [mode, *ia_uplink,
         'spaceProtocolInfo(radio,uplink,svc,ccsds_tm,plain)'], no=[attempt])
    key_grant = 'keyGrant(a,radio,uplink,ccsds_tc,command_auth)'
    targets = ['writableCodeStore(radio)', 'hasBootMemory(radio)']
    effects = ['injectMaliciousCode(a,radio)', 'compromiseBootMem(a,radio)']
    definitions = ['commandDefinition(radio,patch,write_code)', 'commandDefinition(radio,update_boot,write_boot)']
    safe = [*radio, *spacecraft, *targets, *definitions]
    for label, grants in [('no_key', []), ('with_key', [key_grant])]:
        case('ex_safe_mode_definitions_only_' + label, [*safe, *grants],
             yes=[attempt], no=['acceptedCommand(a,radio,patch)', 'acceptedCommand(a,radio,update_boot)',
                                *effects])
    status_command = [*safe, key_grant, 'commandDefinition(radio,status,query_status)',
                      'commandContextAllowed(radio,status)']
    case('ex_safe_mode_read_only_command', status_command,
         yes=[attempt, 'acceptedCommand(a,radio,status)', 'masquerade(a,radio)', 'defenseEvasion(a,sat)'],
         no=['acceptedCommand(a,radio,patch)', 'acceptedCommand(a,radio,update_boot)', *effects])
    case('safe_mode_and_accepted_status_alone',
         [*spacecraft, 'componentOf(radio,sat)', 'acceptedCommand(a,radio,status)',
          'commandDefinition(radio,status,query_status)'],
         no=['defenseEvasion(a,sat)'], kind='isolated_state_contract')
    for command, expected, other in [('patch', effects[0], effects[1]), ('update_boot', effects[1], effects[0])]:
        case('ex_safe_mode_accepted_' + command, [*safe, key_grant, f'commandContextAllowed(radio,{command})'],
             yes=[attempt, f'acceptedCommand(a,radio,{command})', expected], no=[other])
    timed = [*spacecraft, 'componentOf(radio,sat)', 'activatedMaliciousCode(a,radio,user)',
             'usesTimeTrigger(radio)', 'relativeTimeReferenceEvent(radio,boot)', 'triggerSatisfied(radio,relative)']
    case('relative_execution_on_safe_spacecraft', timed,
         yes=['relativeTimeSequenceExec(a,radio)', 'timeSyncExec(a,radio)'], no=[attempt, 'defenseEvasion(a,sat)'],
         kind='isolated_state_contract')
    case('ex_safe_mode_replay_evidence', [*replay, *spacecraft, notice],
         yes=['replayCmd(a,radio)', *opportunity, attempt])
    # Replay alone does not establish the EX-0011 command path.
    replay_in_safe_mode = ['replayCmd(a,radio)', 'componentOf(radio,sat)', *spacecraft]
    case('replay_in_safe_spacecraft', replay_in_safe_mode, no=[attempt], kind='isolated_state_contract')
    case('replay_only_component_or_other_satellite_safe',
         ['replayCmd(a,radio)', 'componentOf(radio,sat)', 'satellite(sat)', 'operatingMode(sat,nominal)',
          'operatingMode(radio,safe)', 'satellite(other)', 'operatingMode(other,safe)'],
         no=[attempt], kind='isolated_state_contract')
    jam=['groundStation(gs)','componentOf(jammer,a)','hasRFTransmitter(jammer)','componentOf(receiver,gs)','hasRFReceiver(receiver)','linkCapable(a,gs,downlink,phys)','hasJammer(a)','effectiveInterference(jammer,receiver,downlink)']
    ablate('downlink_jam_victim_receiver',jam,['jamDownlink(a,receiver)','denial(receiver)'],[jam[-1],jam[5]])
    case('downlink_jam_not_satellite',jam+['componentOf(sat_radio,sat)','hasRFTransmitter(sat_radio)','linkCapable(sat,a,downlink,phys)'],no=['jamDownlink(a,sat_radio)'])

    # F02/F08/F12/F13: real control/ingest/write/activation/persistence chain.
    aux=['controlledDevice(a,usb)','auxiliaryDevice(usb,sat)','componentOf(store,sat)','internalBusConnection(usb,store,usb)','interfacePermission(usb,store,write_code)','writableCodeStore(store)','codeActivationPrivilege(store,user)']
    ablate('auxiliary_ingest_then_execution',aux,['injectMaliciousCode(a,store)','execCode(store,user)'],[aux[0],aux[3],aux[4]])
    case('code_staging_needs_activation',aux[:-1],yes=['injectMaliciousCode(a,store)'],no=['execCode(store,user)'])
    case('auxiliary_never_implies_root',aux,no=['execCode(store,root)'])
    boot=['initialExecution(a,boot_app,user)','componentOf(boot_app,sat)','hasBootMemory(boot_app)','operationGrant(boot_app,user,write_boot)','bootActivationPrivilege(boot_app,loader)']
    ablate('boot_write_then_specific_execution',boot,['compromiseBootMem(a,boot_app)','execCode(boot_app,loader)'],[boot[3]])
    case('boot_write_needs_activation',boot[:-1],yes=['compromiseBootMem(a,boot_app)'],no=['execCode(boot_app,loader)'])
    case('boot_not_automatic_persistence_or_root',boot,no=['persistence(a,sat)','execCode(boot_app,root)','backdoor(a,boot_app)'])
    case('boot_persistence_when_retained',boot+['persistentCodeStore(boot_app)'],yes=['persistence(a,sat)'])
    crypto=['attackerLocated(a)','hacl(a,radio,tcp,443)','networkServiceInfo(radio,crypto_service,tcp,443,user)','credentialGrant(a,radio,crypto_service,user)','hasCryptoFunction(radio)','operationGrant(radio,user,disable_encryption)']
    ablate('permitted_nonadmin_crypto_mode',crypto,['disableEncryption(a,radio)'],[crypto[-1],crypto[1]])
    case('ordinary_credential_not_crypto_right',crypto[:-1],no=['disableEncryption(a,radio)'])
    rootkit=['initialExecution(a,fsw,user)','operationGrant(fsw,user,modify_reporting)','reportingHook(fsw)']
    ablate('userspace_reporting_evasion',rootkit,['rootkitEvasion(a,fsw)'],rootkit)
    bdoor=['initialExecution(a,os,root)','runsOn(app,os)','writableCodeStore(app)','interfacePermission(os,app,install_backdoor)','backdoorInstallable(app)']
    ablate('software_backdoor_has_actor_and_install_path',bdoor,['backdoor(a,app)'],[bdoor[-1],bdoor[-2]])
    case('backdoor_other_actor_never_inherits',bdoor,no=['backdoor(undeclared_attacker,app)'])
    trig=bdoor+['codeActivationPrivilege(app,user)','usesTimeTrigger(app)','absoluteTimeTrigger(app,scheduled_epoch)','triggerSatisfied(app,absolute)']
    ablate('absolute_trigger_connects_to_common_execution',trig,['absoluteTimeSequenceExec(a,app)','timeSyncExec(a,app)'],[trig[-1]])

    # F15: retain encrypted metadata; acquire only data actually carried by a readable path.
    capture=radio+['uplinkObservationPath(ground_tx,rx,radio)','missionData(sat,uploaded_table)','missionData(sat,science_archive)','transmittedData(radio,uplink,sat,uploaded_table)']
    case('readable_uplink_only_actual_content',capture,yes=['uplinkExfil(a,radio)','theft(a,sat,uploaded_table)'],no=['theft(a,sat,science_archive)'])
    encrypted=[f.replace('protocolConfService(radio,uplink,ccsds_tc,disabled)','protocolConfService(radio,uplink,ccsds_tc,enabled)') for f in capture]
    case('encrypted_uplink_capture_preserved',encrypted,yes=['uplinkExfil(a,radio)'],no=['theft(a,sat,uploaded_table)','theft(a,sat,science_archive)'])
    case('decrypt_key_unlocks_only_carried_data',encrypted+['keyGrant(a,radio,uplink,ccsds_tc,decrypt)'],yes=['theft(a,sat,uploaded_table)'],no=['theft(a,sat,science_archive)'])
    case('observer_sat_visibility_not_uplink_capture',radio,no=['canCaptureUplinkFrames(a,radio)','eavesdropUplink(a,radio)'])
    case('encrypted_metadata_sidechannel',encrypted+['sideChannelByproduct(radio,timing)','sideChannelRecoverable(radio,timing)'],yes=['sideChannelExfil(a,radio)'],no=['theft(a,sat,science_archive)'])
    # F17: rates and consequence conditions are not implied by one accepted command.
    flood=replay+['trafficSaturation(a,radio,valid)','effectCondition(radio,flooding,denial)']
    case('flood_requires_rate_and_specific_effect',flood,yes=['floodCommands(a,radio)','denial(radio)'],no=['degradation(radio)','destruction(radio)'])
    case('one_replay_is_not_flood',replay,no=['floodCommands(a,radio)','denial(radio)','degradation(radio)'])
    case('permanent_value_effect_explicit',replay+['effectCondition(radio,value_change,destruction)'],yes=['destruction(radio)','impact(radio,destruction)'])

    # Multi-stage joins: router execution, temporal ISL opportunity and target
    # exploit are all necessary. Reachability is still available without RCE.
    isl=['initialExecution(a,frontend,user)','componentOf(frontend,relay)','componentOf(router,relay)',
         'componentOf(target,destination)','flatBusArchitecture(relay)','internalBusConnection(frontend,router,can)',
         'networkServiceInfo(router,bus_agent,bus,0,router_fw)','vulExists(router,bus_bug,bus_agent,remoteExploit,execCode)',
         'islEndpoint(router)','islEndpoint(target)','linkCapable(relay,destination,isl,frame)',
         'temporalCrosslinkStep(a,relay,destination)','networkServiceInfo(target,isl_agent,isl,0,payload_fw)',
         'vulExists(target,isl_bug,isl_agent,remoteExploit,execCode)']
    ablate('bus_then_temporal_isl_then_target_rce',isl,['lateralMovementComp(a,router,relay,target,destination)'],
           [isl[7],isl[10],isl[11],isl[-1]])
    case('isl_reach_without_target_execution',isl[:-1],yes=['netAccess(target,isl,0)'],no=['execCode(target,payload_fw)','lateralMovementComp(a,router,relay,target,destination)'])
    for phase in ('atloAccess','supplyChainAccess'):
        controlled=[f'{phase}(a,sat)','componentOf(store,sat)','supplyArtifactControl(a,store,write_boot)','hasBootMemory(store)','bootActivationPrivilege(store,loader)']
        ablate('scoped_'+phase.lower(),controlled,['compromiseBootMem(a,store)','execCode(store,loader)'],[controlled[0],controlled[2]])
    station=['groundStation(gs)','componentOf(console,gs)','initialExecution(a,console,operator)',
             'hostControlInterface(console,gs)','operationGrant(console,operator,station_control)']
    ablate('actual_ground_station_control',station,['compromiseGS(a,gs)'],[station[3],station[4]])
    collusion=['initialExecution(a,left,user)','initialExecution(a,right,user)','internalBusConnection(left,right,can)','collusionChannel(left,right)']
    ablate('distinct_coordinated_components',collusion,['componentCollusion(a,left,right)'],[collusion[-1],collusion[1]])
    case('self_collusion_rejected',['initialExecution(a,left,user)','internalBusConnection(left,left,can)','collusionChannel(left,left)'],no=['componentCollusion(a,left,left)'])
    from .repair_cases import repair_cases
    cases.extend(repair_cases())
    return cases
