"""Negative and positive acceptance cases for repairs A01-A06.

Historical audit_probes.py remains frozen as evidence of the pre-fix behavior.
"""
from .audit_probes import probes

def repair_cases():
    old={c['id']:c for c in probes()};cases=[]
    def add(name,facts,yes=(),no=(),issue=''):
        cases.append(dict(id='repair_'+name,kind='audit_repair',issue=issue,
                          facts=list(dict.fromkeys(['attacker(a)',*facts])),yes=list(yes),no=list(no)))
    def ablate(name,facts,positive,required,issue):
        add(name,facts,positive,issue=issue)
        for i,fact in enumerate(required):
            add(name+f'_missing_{i}',[f for f in facts if f!=fact],no=positive,issue=issue)
    user=old['unreachable_scoped_credential_creates_control_path']
    usergoal=user['yes'][0]
    add('unreachable_credentials',user['facts'],no=user['yes'],issue='A01')
    reachable=user['facts']+['attackerLocated(a)','hacl(a,user_console,tcp,22)',
        'networkServiceInfo(user_console,unreachable_login,tcp,22,viewer)']
    add('reachable_viewer_is_not_controller',reachable,yes=['authenticatedAccess(a,user_console)'],no=[usergoal],issue='A01')
    privileged=reachable+['operationGrant(user_console,viewer,send_commands)']
    ablate('permitted_control_session',privileged,[usergoal],[privileged[-1],'hacl(a,user_console,tcp,22)'],issue='A01')
    executed=[f for f in user['facts'] if not f.startswith('credentialGrant')]+['initialExecution(a,user_console,operator)','operationGrant(user_console,operator,send_commands)']
    ablate('controlled_source_can_forward',executed,[usergoal],executed[-2:],issue='A01')

    bus=old['unreadable_recording_can_be_replayed_on_bus'];bg=bus['yes'][0]
    add('bus_recording_requires_read',bus['facts'],no=[bg],issue='A02')
    ablate('readable_bus_recording',bus['facts']+['localFileProtection(src,user,read,protected_log)'],[bg],
        ['localFileProtection(src,user,read,protected_log)','replayContextAllowed(dst,set_value)'],issue='A02')
    add('different_file_read_cannot_replay',bus['facts']+['localFileProtection(src,user,read,readme)'],no=[bg],issue='A02')

    staged=old['staged_inactive_code_reports_triggered_execution'];triggers=staged['yes'][1:]
    add('staged_code_is_inactive',staged['facts'],yes=['injectMaliciousCode(a,store)'],no=triggers,issue='A03')
    active=staged['facts']+['codeActivationPrivilege(store,payload_user)']
    ablate('activated_staged_code',active,[*triggers,'execCode(store,payload_user)'],[active[-1]],issue='A03')
    add('activated_code_retains_role',active,no=['execCode(store,root)'],issue='A03')
    for kind,goal in [('relative','relativeTimeSequenceExec(a,store)'),('pnt','pntGeofence(a,store)')]:
        add('activation_without_'+kind+'_trigger',[f for f in active if f!=f'triggerSatisfied(store,{kind})'],no=[goal],issue='A03')
    installed=['initialExecution(a,os,root)','runsOn(app,os)','writableCodeStore(app)',
        'interfacePermission(os,app,install_backdoor)','backdoorInstallable(app)',
        'usesTimeTrigger(app)','absoluteTimeTrigger(app,epoch)','relativeTimeReferenceEvent(app,boot)',
        'usesPNTExecutionTrigger(app)','triggerSatisfied(app,pnt)','triggerSatisfied(app,time)',
        'triggerSatisfied(app,absolute)','triggerSatisfied(app,relative)']
    bg=['timeSyncExec(a,app)','absoluteTimeSequenceExec(a,app)','relativeTimeSequenceExec(a,app)','pntGeofence(a,app)']
    add('installed_backdoor_needs_activation',installed,yes=['backdoor(a,app)'],no=bg,issue='A03')
    ablate('executable_backdoor_activation',installed+['codeActivationPrivilege(app,task_role)'],bg,
        ['codeActivationPrivilege(app,task_role)'],issue='A03')
    add('backdoor_pnt_needs_trigger',[f for f in installed if f!='triggerSatisfied(app,pnt)']+['codeActivationPrivilege(app,task_role)'],no=['pntGeofence(a,app)'],issue='A03')
    authdoor=['initialExecution(a,app,user)','hasAuthFunction(app)','operationGrant(app,user,modify_auth)',
        'operationGrant(app,user,install_backdoor)','backdoorInstallable(app)','codeActivationPrivilege(app,user)',
        'usesTimeTrigger(app)','triggerSatisfied(app,time)']
    add('auth_backdoor_is_not_code',authdoor,yes=['backdoor(a,app)'],no=['activatedMaliciousCode(a,app,user)','timeSyncExec(a,app)'],issue='A03')
    boot=['initialExecution(a,boot,user)','hasBootMemory(boot)','operationGrant(boot,user,write_boot)',
        'bootActivationPrivilege(boot,loader)','usesTimeTrigger(boot)','triggerSatisfied(boot,time)']
    ablate('boot_activation_remains_supported',boot,['timeSyncExec(a,boot)','activatedMaliciousCode(a,boot,loader)'],[boot[3]],issue='A03')
    hardware=['initialExecution(a,controller,user)','componentOf(controller,sat)','hwLogicFlaw(controller)',
        'reconSourceAvailable(sat,open_source,firmware)','operationGrant(controller,user,hardware_control)',
        'hardwareExecutionPrivilege(controller,hw_role)','usesTimeTrigger(controller)','triggerSatisfied(controller,time)']
    ablate('hardware_activation_remains_supported',hardware,['timeSyncExec(a,controller)','activatedMaliciousCode(a,controller,hw_role)'],
        ['hardwareExecutionPrivilege(controller,hw_role)'],issue='A03')

    bad=old['wrong_exploit_and_service_create_host_opportunity'];hg='hostSpacecraftOpportunity(a,host_sat)'
    add('wrong_exploit_service',bad['facts'],yes=['obtainedExploit(a,host_radio)'],no=[hg],issue='A04')
    good=bad['facts']+['exploitArtifact(repository,exploit_file,host_radio,matching_bug)',
        'vulExists(host_radio,matching_bug,control_api,remoteExploit,privEscalation)',
        'spaceProtocolInfo(host_radio,uplink,control_api,ccsds_tc,plain)']
    ablate('matching_exploit_handler',good,[hg],good[-3:]+['linkCapable(a,host_sat,uplink,frame)'],issue='A04')
    add('wrong_rf_handler',[f for f in good if not f.startswith('spaceProtocolInfo')]+[
        'spaceProtocolInfo(host_radio,uplink,different_handler,ccsds_tc,plain)'],no=[hg],issue='A04')

    gs=old['ground_exfil_path_inherits_other_sites_data']['facts']
    add('ground_data_provenance',gs,yes=['compromisedGSExfil(a,sat)','theft(a,sat,status_data)',
        'obtainedMissionData(a,sat,science_data)','groundExfilData(a,gs,gs,status_file,sat,status_data)'],
        no=['theft(a,sat,science_data)'],issue='A05')
    gsdata=gs+['localFileProtection(gs,operator,read,gs_science)','dataArtifact(gs,gs_science,sat,science_data)']
    ablate('ground_actual_science_data',gsdata,['theft(a,sat,science_data)'],gsdata[-2:],issue='A05')
    sub=[f.replace('localFileProtection(gs,operator,read,status_file)','localFileProtection(data_node,reader,read,status_file)').replace('dataArtifact(gs,status_file,sat,status_data)','dataArtifact(data_node,status_file,sat,status_data)') for f in gs]
    sub+=['componentOf(data_node,gs)','initialExecution(a,data_node,reader)']
    add('ground_component_data',sub,yes=['theft(a,sat,status_data)','groundExfilData(a,gs,data_node,status_file,sat,status_data)'],no=['theft(a,sat,science_data)'],issue='A05')
    # A complete developer artifact -> installed implant -> actual data egress.
    developer=['attackerLocated(a)','hacl(a,dev,tcp,443)','networkServiceInfo(dev,build_api,tcp,443,builder)',
        'credentialGrant(a,dev,build_api,builder)','localFileProtection(dev,builder,read,source)',
        'localFileProtection(dev,builder,write,source)','developerImplantOrigin(dev,source,implant)',
        'componentOf(implant,sat)','controlledDevice(a,usb)','auxiliaryDevice(usb,sat)',
        'internalBusConnection(usb,implant,usb)','interfacePermission(usb,implant,write_code)','writableCodeStore(implant)',
        'codeActivationPrivilege(implant,task)','missionData(sat,science)',
        'initialExecution(a,archive,user)','localFileProtection(archive,user,read,archive_file)','dataArtifact(archive,archive_file,sat,science)']
    add('developer_requires_own_egress',developer,yes=['devSiteExfil(a,implant)','obtainedMissionData(a,sat,science)'],no=['theft(a,sat,science)'],issue='A05')
    ablate('developer_scoped_egress',developer+['exfilChannelData(implant,developer,sat,science)'],['theft(a,sat,science)'],
        ['exfilChannelData(implant,developer,sat,science)','developerImplantOrigin(dev,source,implant)'],issue='A05')
    add('developer_wrong_component',developer+['componentOf(other,sat)','exfilChannelData(other,developer,sat,science)'],no=['theft(a,sat,science)'],issue='A05')
    # Other channel tests use explicit primitive paths, no seeded derived results.
    partner=['initialExecution(a,partner,user)','trustedRelationship(partner,sat)','groundStation(gs)','compLink(gs,sat)',
        'hacl(partner,gs,tcp,443)','localFileProtection(partner,user,read,file)','dataArtifact(partner,file,sat,status)',
        'missionData(sat,status)','missionData(sat,science)','initialExecution(a,archive,user)',
        'localFileProtection(archive,user,read,archive_file)','dataArtifact(archive,archive_file,sat,science)']
    add('partner_data_provenance',partner,yes=['partnerSiteExfil(a,sat)','theft(a,sat,status)'],no=['theft(a,sat,science)'],issue='A05')
    radio=['componentOf(rx,a)','hasRFReceiver(rx)','componentOf(radio,sat)','hasRFTransmitter(radio)',
        'componentRole(radio,transponder)','initialExecution(a,radio,operator)','operationGrant(radio,operator,configure_comms)',
        'modifiableCommsConfig(radio)','transponderForwardPath(radio)','linkCapable(sat,a,downlink,frame)',
        'missionData(sat,science)','initialExecution(a,archive,user)','localFileProtection(archive,user,read,file)',
        'dataArtifact(archive,file,sat,science)']
    add('configured_channel_needs_data',radio,yes=['commsExfil(a,radio)'],no=['theft(a,sat,science)'],issue='A05')
    ablate('configured_channel_own_data',radio+['exfilChannelData(radio,configured,sat,science)'],['theft(a,sat,science)'],
        ['exfilChannelData(radio,configured,sat,science)'],issue='A05')
    add('wrong_channel_does_not_count',radio+['exfilChannelData(radio,payload,sat,science)'],no=['theft(a,sat,science)'],issue='A05')
    oob=[f for f in radio if f not in ['componentRole(radio,transponder)','transponderForwardPath(radio)']]+[
        'groundStation(gs)','initialExecution(a,gs,operator)','compLink(gs,sat)',
        'backupChannel(sat,backup,active)','backupGroundPath(backup)','hasOOBLink(sat)','controlsOOBLink(a,sat)']
    add('oob_needs_actual_data',oob,yes=['oobCommsExfil(a,sat)'],no=['theft(a,sat,science)'],issue='A05')
    ablate('oob_own_data',oob+['exfilChannelData(radio,oob,sat,science)'],['theft(a,sat,science)'],
        ['exfilChannelData(radio,oob,sat,science)','controlsOOBLink(a,sat)'],issue='A05')
    add('oob_wrong_component',oob+['componentOf(other,sat)','exfilChannelData(other,oob,sat,science)'],no=['theft(a,sat,science)'],issue='A05')
    payload=['attackerLocated(a)','hacl(a,iface,tcp,443)','networkServiceInfo(iface,console,tcp,443,operator)',
        'credentialGrant(a,iface,console,operator)','payloadAccessFromInterface(iface,payload)',
        'initialExecution(a,payload,operator)','operationGrant(payload,operator,send_commands)',
        'componentOf(payload,sat)','isPayload(payload,sat)','payloadCommandPath(payload)','payloadCommChannel(payload)',
        'missionData(sat,science)','initialExecution(a,archive,user)','localFileProtection(archive,user,read,file)',
        'dataArtifact(archive,file,sat,science)']
    add('payload_needs_actual_data',payload,yes=['payloadCommsExfil(a,payload)'],no=['theft(a,sat,science)'],issue='A05')
    ablate('payload_own_data',payload+['exfilChannelData(payload,payload,sat,science)'],['theft(a,sat,science)'],
        ['exfilChannelData(payload,payload,sat,science)','payloadCommChannel(payload)'],issue='A05')
    add('payload_wrong_component',payload+['componentOf(other,sat)','exfilChannelData(other,payload,sat,science)'],no=['theft(a,sat,science)'],issue='A05')

    rf=old['rf_terminal_typo_is_accepted_as_isl']
    add('rf_isl_typo_does_not_bridge',rf['facts'],no=rf['yes'],issue='A06')
    isl=[f for f in rf['facts'] if not f.startswith('rfEndpoint')]+['islEndpoint(tx)','islEndpoint(rx)']
    ablate('real_isl_endpoints',isl,rf['yes'],isl[-2:],issue='A06')
    for direction in ['uplink','downlink']:
        actual=[f.replace(',isl)',','+direction+')').replace(',isl,',','+direction+',') for f in rf['facts']]
        add('rf_'+direction,actual,yes=[f'compLinkCapable(tx,relay,rx,target,{direction},frame)'],issue='A06')
    return cases
