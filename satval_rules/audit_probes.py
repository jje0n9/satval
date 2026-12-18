"""Independent semantic counterexamples for the 489-rule audit.

These assert OBSERVED problematic behavior. Passing reproduces a finding; it
does not mean that behavior is acceptable. Production rules are not patched.
"""
def probes():
    result=[]
    def add(name,facts,yes,no=(),rules=()):
        result.append(dict(id=name,kind='semantic_counterexample',facts=['attacker(a)',*facts],yes=yes,no=no,rules=rules))
    user=['credentialGrant(a,user_console,unreachable_login,viewer)',
          'componentOf(user_console,sat)','componentOf(command_processor,sat)',
          'hacl(user_console,command_processor,tcp,443)',
          'networkServiceInfo(command_processor,command_api,tcp,443,operator)','controlPlaneService(tcp,443)']
    add('unreachable_scoped_credential_creates_control_path',user,
        ['trustedUserControlPath(a,user_console,command_processor,sat,tcp,443)','trustedPathOpportunity(a,sat,user_segment)'],
        ['authenticatedAccess(a,user_console)','netAccess(user_console,tcp,443)'],[135,136])
    bus=['initialExecution(a,src,user)','componentOf(src,sat)','componentOf(dst,sat)',
         'internalBusConnection(src,dst,can)','busOriginValidationWeak(dst)',
         'replayArtifact(src,protected_log,dst,set_value)','replayContextAllowed(dst,set_value)']
    add('unreadable_recording_can_be_replayed_on_bus',bus,['replayBus(a,src,dst)'],['readableArtifact(a,src,protected_log)'],[160])
    staged=['controlledDevice(a,usb)','auxiliaryDevice(usb,sat)','componentOf(store,sat)',
            'internalBusConnection(usb,store,usb)','interfacePermission(usb,store,write_code)','writableCodeStore(store)',
            'usesTimeTrigger(store)','relativeTimeReferenceEvent(store,boot_event)','triggerSatisfied(store,relative)',
            'usesPNTExecutionTrigger(store)','triggerSatisfied(store,pnt)']
    add('staged_inactive_code_reports_triggered_execution',staged,
        ['injectMaliciousCode(a,store)','relativeTimeSequenceExec(a,store)','timeSyncExec(a,store)','pntGeofence(a,store)'],
        ['execCode(store,user)','execCode(store,root)'],[162,187,476])
    exploit=['initialExecution(a,repository,user)','localFileProtection(repository,user,read,exploit_file)',
             'exploitArtifact(repository,exploit_file,host_radio,local_bug)',
             'vulExists(host_radio,local_bug,offline_tool,localExploit,execCode)',
             'vulExists(host_radio,different_remote_bug,other_parser,remoteExploit,privEscalation)',
             'componentOf(host_radio,host_sat)','networkServiceInfo(host_radio,control_api,ctrl,0,operator)',
             'componentOf(tx,a)','hasRFTransmitter(tx)','hasRFReceiver(host_radio)',
             'linkCapable(a,host_sat,uplink,frame)']
    add('wrong_exploit_and_service_create_host_opportunity',exploit,
        ['obtainedExploit(a,host_radio)','hostSpacecraftOpportunity(a,host_sat)'],
        ['execCode(host_radio,operator)','netAccess(host_radio,ctrl,0)'],[78,149])
    exfil=['groundStation(gs)','compLink(gs,sat)','initialExecution(a,gs,operator)',
           'operationGrant(gs,operator,station_control)','localFileProtection(gs,operator,read,status_file)',
           'dataArtifact(gs,status_file,sat,status_data)','initialExecution(a,archive,user)',
           'localFileProtection(archive,user,read,science_file)','dataArtifact(archive,science_file,sat,science_data)',
           'missionData(sat,status_data)','missionData(sat,science_data)']
    add('ground_exfil_path_inherits_other_sites_data',exfil,
        ['compromisedGSExfil(a,sat)','obtainedMissionData(a,sat,science_data)','theft(a,sat,science_data)'],
        ['readableArtifact(a,gs,science_file)'],[367,369,465])
    malformed=['componentOf(tx,relay)','componentOf(rx,target)','hasRFTransmitter(tx)','hasRFReceiver(rx)',
               'rfEndpoint(tx,isl)','rfEndpoint(rx,isl)','linkCapable(relay,target,isl,frame)']
    add('rf_terminal_typo_is_accepted_as_isl',malformed,['compLinkCapable(tx,relay,rx,target,isl,frame)'],['islEndpoint(tx)','islEndpoint(rx)'],[392])
    return result
