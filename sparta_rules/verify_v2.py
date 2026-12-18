"""Run argument-level positive/negative XSB cases for the reviewed v2 rules."""
from __future__ import annotations

import json
from pathlib import Path

from satval_rules.verify import run_xsb, xsb_program

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/01a230a3-292e-7120-9d10-c47b92441870/v2_verification"

BASE = [
    "asset(s1,satellite)",
    "flow(u1,g1,c1)", "flowKind(u1,uplink)", "carries(u1,command)",
    "componentOf(c1,s1)", "role(c1,com)",
]

COMMAND_PATH = [
    "entryPoint(e1)", "groundPath(e1,g1,r1)",
    "initialControl(cred1,credential)", "credentialScope(cred1,g1,command)",
    "componentOf(g1,gs1)", "groundRole(gs1,s1,primary)",
    "flow(u1,g1,c1)", "flowKind(u1,uplink)", "carries(u1,command)",
    "componentOf(c1,s1)", "link(g1,c1,u1,rf_frame)",
    "flow(bus1,c1,unit1)", "carries(bus1,command)",
    "componentOf(unit1,s1)", "func(unit1,configuration_write)",
]
EM_KEY_PATH = BASE + [
    "componentOf(auth1,s1)", "hasInterface(auth1,em_exposure)",
    "authProcessorFor(auth1,u1)", "initialControl(em1,em_receiver)",
    "physicalOpportunity(em1,auth1,em_observation)",
    "flowProtection(u1,source_auth,used)",
    "initialControl(tx1,rf_transmitter)", "link(tx1,c1,u1,rf_frame)",
    "flow(cb1,c1,cdh1)", "carries(cb1,command)",
    "componentOf(cdh1,s1)", "role(cdh1,cdh)",
    "flow(pb1,cdh1,payload1)", "carries(pb1,command)",
    "componentOf(payload1,s1)", "role(payload1,payload)",
]
EXTRA_CASES = [
    dict(id="gt_c2_rogue_replay", facts=[
        "flow(u1,g1,c1)", "flowKind(u1,uplink)", "carries(u1,command)",
        "componentOf(c1,s1)", "role(c1,com)",
        "initialControl(rx1,rf_receiver)", "link(g1,rx1,u1,rf_frame)",
        "initialControl(tx1,rf_transmitter)", "link(tx1,c1,u1,rf_frame)"],
         yes=["observedUplink(s1,u1)", "initialAccess(s1,rogue_ground)",
              "capturedTraffic(s1,u1,command)", "replaySubmitted(s1,u1)"],
         no=["replaySubmitted(s2,u1)"]),
    dict(id="procured_pnt_spoofer", facts=[
        "procurementOption(sp1,market,pnt_spoofer)",
        "flow(p1,navsrc,pntrx)", "flowKind(p1,environment_signal)",
        "carries(p1,pnt)", "componentOf(pntrx,s1)",
        "role(pntrx,pnt_receiver)", "link(sp1,pntrx,p1,rf_signal)"],
         yes=["attackerControls(sp1,pnt_spoofer)", "spoofedInput(s1,pnt)"],
         no=["attackerControls(sp1,jammer)"]),
    dict(id="jammer_cannot_spoof", facts=[
        "procurementOption(j1,market,jammer)",
        "flow(p1,navsrc,pntrx)", "flowKind(p1,environment_signal)",
        "carries(p1,pnt)", "componentOf(pntrx,s1)",
        "role(pntrx,pnt_receiver)", "link(j1,pntrx,p1,rf_signal)"],
         yes=["attackerControls(j1,jammer)"],
         no=["attackerControls(j1,pnt_spoofer)", "spoofedInput(s1,pnt)"]),
    dict(id="emp_to_sensitive_upset", facts=[
        "procurementOption(em1,market,emp_asset)",
        "componentOf(logic1,s1)", "func(logic1,seu_sensitive)",
        "physicalOpportunity(em1,logic1,emp_exposure)"],
         yes=["attackerControls(em1,emp_asset)",
              "physicalEffectOn(s1,logic1,emp_exposure)",
              "hardwareEffect(s1,single_event_upset)"],
         no=["hardwareEffect(s2,single_event_upset)"]),
    dict(id="poisoned_update_not_collusion", facts=[
        "initialMode(s1,pre_launch)", "entryPoint(e1)",
        "groundPath(e1,store1,r1)",
        "initialControl(cred1,credential)",
        "credentialScope(cred1,store1,write)",
        "stores(store1,update_package,s1)",
        "componentOf(store1,supplier1)", "asset(supplier1,supplier)"],
         yes=["supplyChainPoisoned(s1,update_package)"],
         no=["evasionEffect(s1,component_collusion)"]),
    dict(id="propulsion_safing_bridge", facts=COMMAND_PATH+[
        "role(unit1,propulsion)", "func(unit1,propulsion_safety_limit)",
        "initialMode(s1,operational)", "flow(ps1,unit1,fdir1)",
        "carries(ps1,status_event)", "componentOf(fdir1,s1)",
        "func(fdir1,propulsion_fault_safing)"],
         yes=["propulsionSafetyLimitChanged(s1,unit1)",
              "safeModeInduced(s1)", "impact(s1,'IMP-0008')"],
         no=["impact(s2,'IMP-0008')"]),
    dict(id="propulsion_value_without_safing", facts=COMMAND_PATH+[
        "role(unit1,propulsion)", "initialMode(s1,operational)",
        "flow(ps1,unit1,fdir1)", "carries(ps1,status_event)",
        "componentOf(fdir1,s1)"],
         yes=["onboardValueChanged(s1,propulsion)", "impact(s1,'IMP-0009')"],
         no=["propulsionSafetyLimitChanged(s1,unit1)",
             "safeModeInduced(s1)", "impact(s1,'IMP-0008')"]),
    dict(id="propulsion_safing_wrong_flow", facts=COMMAND_PATH+[
        "role(unit1,propulsion)", "func(unit1,propulsion_safety_limit)",
        "initialMode(s1,operational)", "flow(ps1,unit1,other1)",
        "carries(ps1,status_event)", "componentOf(fdir1,s1)",
        "func(fdir1,propulsion_fault_safing)"],
         yes=["propulsionSafetyLimitChanged(s1,unit1)"],
         no=["safeModeInduced(s1)", "impact(s1,'IMP-0008')"]),
    dict(id="configuration_impact", facts=COMMAND_PATH+["role(unit1,eps)"],
         yes=["writableUnit(s1,unit1)", "onboardValueChanged(s1,power)",
              "impact(s1,'IMP-0009')"],
         no=["impact(s1,'IMP-0010')", "impact(s2,'IMP-0009')"]),
    dict(id="payload_data_impact", facts=COMMAND_PATH+["role(unit1,payload)"],
         yes=["onboardValueChanged(s1,payload_data)", "impact(s1,'IMP-0010')"],
         no=["impact(s1,'IMP-0014')"]),
    dict(id="timing_impact", facts=COMMAND_PATH+["role(unit1,clock)"],
         yes=["onboardValueChanged(s1,clock)", "impact(s1,'IMP-0014')"],
         no=["impact(s2,'IMP-0014')"]),
    dict(id="software_supply_chain_impact", facts=[
        "initialMode(s1,pre_launch)", "entryPoint(e1)",
        "groundPath(e1,store1,r1)", "initialControl(cred1,credential)",
        "credentialScope(cred1,store1,write)", "stores(store1,software_dependency,s1)",
        "componentOf(store1,supplier1)", "asset(supplier1,supplier)",
        "componentOf(loader1,s1)", "func(loader1,software_package_load)"],
         yes=["supplyChainPoisoned(s1,software_dependency)", "malwareInstalled(s1)",
              "impact(s1,'IMP-0012')"],
         no=["impact(s2,'IMP-0012')"]),
    dict(id="pnt_spoof_impact", facts=[
        "initialControl(sp1,pnt_spoofer)", "flow(p1,navsrc,pntrx)",
        "flowKind(p1,environment_signal)", "carries(p1,pnt)",
        "componentOf(pntrx,s1)", "role(pntrx,pnt_receiver)",
        "link(sp1,pntrx,p1,rf_signal)"],
         yes=["spoofedInput(s1,pnt)", "impact(s1,'IMP-0014')"],
         no=["impact(s2,'IMP-0014')"]),
    dict(id="pnt_no_reach", facts=[
        "initialControl(sp1,pnt_spoofer)", "flow(p1,navsrc,pntrx)",
        "flowKind(p1,environment_signal)", "carries(p1,pnt)",
        "componentOf(pntrx,s1)", "role(pntrx,pnt_receiver)"],
         yes=[], no=["spoofedInput(s1,pnt)", "impact(s1,'IMP-0014')"]),
    dict(id="laser_sensor_data", facts=[
        "initialControl(l1,laser_hpm)", "componentOf(sensor1,s1)",
        "role(sensor1,sensor)", "flow(sf1,sensor1,processor1)",
        "carries(sf1,sensor_data)",
        "physicalOpportunity(l1,sensor1,laser_exposure)"],
         yes=["physicalEffectOn(s1,sensor1,laser_exposure)",
              "physicalEffectOn(s1,sensor1,nonkinetic)", "impact(s1,'IMP-0010')"],
         no=["impact(s2,'IMP-0010')"]),
    dict(id="laser_wrong_target", facts=[
        "initialControl(l1,laser_hpm)", "componentOf(sensor1,s1)",
        "role(sensor1,sensor)", "flow(sf1,sensor1,processor1)",
        "carries(sf1,sensor_data)",
        "physicalOpportunity(l1,sensor2,laser_exposure)"],
         yes=[], no=["physicalEffectOn(s1,sensor1,nonkinetic)",
                     "impact(s1,'IMP-0010')"]),
    dict(id="em_key_to_lateral_and_persistence", facts=EM_KEY_PATH,
         yes=["sideChannelData(s1,em)", "recoveredKey(s1,u1,em)",
              "attackerKeyForFlow(s1,u1)", "lateralReach(s1,payload1)",
              "persistentAccess(s1,credentialed_command)"],
         no=["attackerKeyForFlow(s2,u1)", "lateralReach(s2,payload1)"]),
    dict(id="em_missing_auth_binding", facts=[f for f in EM_KEY_PATH
         if f != "authProcessorFor(auth1,u1)"],
         yes=["sideChannelObservable(em1,auth1,em)"],
         no=["recoveredKey(s1,u1,em)", "attackerKeyForFlow(s1,u1)",
             "lateralReach(s1,payload1)"]),
    dict(id="power_bits_are_not_full_key", facts=BASE + [
        "componentOf(auth1,s1)", "hasInterface(auth1,power_exposure)",
        "authProcessorFor(auth1,u1)", "initialControl(probe1,power_probe)",
        "physicalOpportunity(probe1,auth1,power_observation)"],
         yes=["sideChannelData(s1,power)"],
         no=["attackerKeyForFlow(s1,u1)", "attackerKeyMaterial(s1)"]),
    dict(id="proximity_key_recovery", facts=BASE + [
        "initialControl(platform1,satellite)", "initialControl(instr1,em_receiver)",
        "componentOf(instr1,platform1)",
        "physicalOpportunity(platform1,s1,proximity)",
        "physicalOpportunity(instr1,auth1,em_observation)",
        "componentOf(auth1,s1)", "hasInterface(auth1,em_exposure)",
        "authProcessorFor(auth1,u1)"],
         yes=["knowledge(s1,proximity_emissions)",
              "initialAccess(s1,proximity_emanations)",
              "sideChannelData(s1,proximity)",
              "recoveredKey(s1,u1,emanations)",
              "recoveredKey(s1,u1,proximity)"],
         no=["recoveredKey(s2,u1,proximity)"]),
    dict(id="full_downlink_command_echo", facts=BASE + [
        "componentOf(store1,s1)", "stores(store1,accepted_command_pdu,s1)",
        "records(store1,u1,accepted_command_pdu)",
        "flow(out1,store1,c1)", "carries(out1,accepted_command_pdu)",
        "flow(d1,c1,groundrx1)", "flowKind(d1,downlink)",
        "carries(d1,accepted_command_pdu)",
        "initialControl(rx1,rf_receiver)", "link(c1,rx1,d1,rf_frame)",
        "initialControl(tx1,rf_transmitter)", "link(tx1,c1,u1,rf_frame)"],
         yes=["capturedTraffic(s1,u1,command)", "replaySubmitted(s1,u1)"],
         no=["capturedTraffic(s2,u1,command)"]),
    dict(id="downlink_event_not_full_command", facts=BASE + [
        "componentOf(store1,s1)", "stores(store1,accepted_command_pdu,s1)",
        "records(store1,u1,accepted_command_pdu)",
        "flow(out1,store1,c1)", "carries(out1,accepted_command_pdu)",
        "flow(d1,c1,groundrx1)", "flowKind(d1,downlink)",
        "carries(d1,status_event)", "initialControl(rx1,rf_receiver)",
        "link(c1,rx1,d1,rf_frame)", "initialControl(tx1,rf_transmitter)",
        "link(tx1,c1,u1,rf_frame)"],
         yes=["observedDownlink(s1,d1)"],
         no=["capturedTraffic(s1,u1,command)", "replaySubmitted(s1,u1)"]),
    dict(id="two_poisoned_modules_collude", facts=[
        "initialMode(s1,pre_launch)", "entryPoint(e1)",
        "groundPath(e1,store1,r1)",
        "initialControl(cred1,credential)",
        "credentialScope(cred1,store1,write)",
        "stores(store1,update_package,s1)",
        "flow(p1,store1,m1)", "carries(p1,update_package)",
        "flow(p2,store1,m2)", "carries(p2,update_package)",
        "componentOf(m1,s1)", "componentOf(m2,s1)",
        "role(m1,software_module)", "role(m2,software_module)",
        "func(m1,software_package_load)", "func(m2,software_package_load)",
        "flow(bus1,m1,m2)", "carries(bus1,bus_frame)",
        "scenarioEvent(s1,geofence_trigger)",
        "componentOf(nav1,s1)", "func(nav1,navigation_solution)",
        "flow(feed1,m2,com1)", "carries(feed1,payload_science)",
        "componentOf(com1,s1)", "flow(d1,com1,groundrx1)",
        "flowKind(d1,downlink)", "carries(d1,payload_science)",
        "initialControl(rx1,rf_receiver)", "link(com1,rx1,d1,rf_frame)"],
         yes=["poisonedPackageStore(s1,store1)",
              "compromisedSoftwareModule(s1,m1)",
              "compromisedSoftwareModule(s1,m2)",
              "malwareInstalled(s1)", "timedExecution(s1,geofence)",
              "evasionEffect(s1,component_collusion)",
              "capturedTraffic(s1,d1,payload_science)"],
         no=["evasionEffect(s2,component_collusion)"]),
    dict(id="one_module_cannot_collude_with_self", facts=[
        "initialMode(s1,pre_launch)", "entryPoint(e1)",
        "groundPath(e1,store1,r1)",
        "initialControl(cred1,credential)",
        "credentialScope(cred1,store1,write)",
        "stores(store1,update_package,s1)",
        "flow(p1,store1,m1)", "carries(p1,update_package)",
        "componentOf(m1,s1)", "role(m1,software_module)",
        "func(m1,software_package_load)",
        "flow(bus1,m1,m1)", "carries(bus1,bus_frame)"],
         yes=["compromisedSoftwareModule(s1,m1)"],
         no=["evasionEffect(s1,component_collusion)"]),
    dict(id="debug_access_is_not_design_flaw", facts=[
        "initialControl(tool1,exploit_tool)",
        "toolTargetRole(tool1,hardware)",
        "componentOf(unit1,s1)", "hasInterface(unit1,test_debug)",
        "initialControl(probe1,maintenance_tool)",
        "physicalOpportunity(probe1,unit1,test_access)"],
         yes=["hardwareFlawAttempt(s1,unit1)"],
         no=["hardwareEffect(s1,design_flaw)", "impact(s1,'IMP-0011')"]),
    dict(id="bus_arbitration_flow_scenario", facts=[
        "initialControl(tool1,exploit_tool)",
        "toolTargetRole(tool1,hardware)",
        "componentOf(unit1,s1)", "hasInterface(unit1,test_debug)",
        "initialControl(probe1,maintenance_tool)",
        "physicalOpportunity(probe1,unit1,test_access)",
        "func(unit1,bus_arbitration)",
        "flow(bus1,unit1,target1)", "flowKind(bus1,intra_segment)",
        "carries(bus1,command)", "componentOf(target1,s1)"],
         yes=["hardwareFlawAttempt(s1,unit1)",
              "busSequenceAltered(s1,bus1)", "impact(s1,'IMP-0011')"],
         no=["busSequenceAltered(s2,bus1)"],),
]

CASES = [
    dict(id="uplink_jam", facts=BASE+["initialControl(j1,jammer)", "link(j1,c1,u1,rf_signal)"],
         yes=["uplinkJammed(s1,u1)", "invalidInputLoad(s1,c1)", "impact(s1,'IMP-0011')", "impact(s1,'IMP-0013')"],
         no=["impact(s2,'IMP-0011')", "downlinkJammed(s1,u1)"]),
    dict(id="jammer_not_controlled", facts=BASE+["link(j1,c1,u1,rf_signal)"],
         yes=[], no=["uplinkJammed(s1,u1)", "impact(s1,'IMP-0011')"]),
    dict(id="wrong_uplink_target", facts=BASE+["initialControl(j1,jammer)", "link(j1,c2,u1,rf_signal)"],
         yes=[], no=["uplinkJammed(s1,u1)"]),
    dict(id="downlink_jam", facts=["initialControl(j1,jammer)", "flow(d1,c1,r1)",
              "flowKind(d1,downlink)", "componentOf(c1,s1)", "link(j1,r1,d1,rf_signal)"],
         yes=["downlinkJammed(s1,d1)", "impact(s1,'IMP-0011')"],
         no=["impact(s1,'IMP-0013')", "uplinkJammed(s1,d1)"]),
    dict(id="wrong_downlink_receiver", facts=["initialControl(j1,jammer)", "flow(d1,c1,r1)",
              "flowKind(d1,downlink)", "componentOf(c1,s1)", "link(j1,r2,d1,rf_signal)"],
         yes=[], no=["downlinkJammed(s1,d1)"]),
    dict(id="public_design", facts=["publiclyAvailable(s1,design_config)"],
         yes=["designKnowledge(s1)"], no=["designKnowledge(s2)"]),
    dict(id="stored_not_stolen", facts=["stores(store1,design_config,s1)",
              "componentOf(store1,gs1)", "groundRole(gs1,s1,primary)"],
         yes=[], no=["attackerDataCopy(s1,design_config,store1)", "designKnowledge(s1)"]),
    dict(id="ground_read", facts=["entryPoint(entry1)", "groundPath(entry1,store1,route1)",
              "initialControl(cred1,credential)", "credentialScope(cred1,store1,read)",
              "stores(store1,design_config,s1)", "componentOf(store1,gs1)",
              "groundRole(gs1,s1,primary)"],
         yes=["groundReadAccess(store1,s1)", "groundFoothold(store1,s1)",
              "attackerDataCopy(s1,design_config,store1)", "designKnowledge(s1)"],
         no=["groundCommandAccess(store1,s1)"]),
    dict(id="wrong_store_scope", facts=["entryPoint(entry1)", "groundPath(entry1,store1,route1)",
              "initialControl(cred1,credential)", "credentialScope(cred1,store2,read)",
              "stores(store1,design_config,s1)", "componentOf(store1,gs1)",
              "groundRole(gs1,s1,primary)"],
         yes=[], no=["groundReadAccess(store1,s1)", "attackerDataCopy(s1,design_config,store1)"]),
    dict(id="ground_command", facts=BASE+["entryPoint(entry1)",
              "groundPath(entry1,commander1,route1)", "initialControl(cred1,credential)",
              "credentialScope(cred1,commander1,command)", "componentOf(commander1,gs1)",
              "componentOf(g1,gs1)", "groundRole(gs1,s1,primary)",
              "groundPath(commander1,g1,route2)", "carries(route2,command)",
              "link(g1,c1,u1,rf_frame)"],
         yes=["groundCommandAccess(commander1,s1)", "missionCommandSubmission(s1,u1)"],
         no=["groundReadAccess(commander1,s1)", "impact(s1,'IMP-0007')"]),
    dict(id="ground_command_missing_route", facts=BASE+["entryPoint(entry1)",
              "groundPath(entry1,commander1,route1)", "initialControl(cred1,credential)",
              "credentialScope(cred1,commander1,command)", "componentOf(commander1,gs1)",
              "componentOf(g1,gs1)", "groundRole(gs1,s1,primary)",
              "link(g1,c1,u1,rf_frame)"],
         yes=["groundCommandAccess(commander1,s1)"],
         no=["missionCommandSubmission(s1,u1)"]),
    dict(id="procured_jammer", facts=BASE+["procurementOption(j1,market,jammer)",
              "link(j1,c1,u1,rf_signal)"],
         yes=["attackerControls(j1,jammer)", "uplinkJammed(s1,u1)"],
         no=["attackerControls(j1,rf_receiver)"]),
    dict(id="safe_transition_branch", facts=BASE+["initialControl(j1,jammer)",
              "link(j1,c1,u1,rf_signal)", "initialMode(s1,operational)",
              "componentOf(fdir1,s1)", "func(fdir1,watchdog_fdir)"],
         yes=["safeModeInduced(s1)", "impact(s1,'IMP-0008')"],
         no=["safeModeInduced(s2)"]),
    dict(id="safe_transition_missing_fdir", facts=BASE+["initialControl(j1,jammer)",
              "link(j1,c1,u1,rf_signal)", "initialMode(s1,operational)"],
         yes=["impact(s1,'IMP-0011')"],
         no=["safeModeInduced(s1)", "impact(s1,'IMP-0008')"]),
    dict(id="replay_export", facts=BASE+["entryPoint(entry1)",
              "groundPath(entry1,store1,route1)", "initialControl(cred1,credential)",
              "credentialScope(cred1,store1,read)", "stores(store1,accepted_data_export_command,s1)",
              "records(store1,u1,accepted_data_export_command)", "componentOf(store1,gs1)",
              "groundRole(gs1,s1,primary)", "initialControl(tx1,rf_transmitter)",
              "link(tx1,c1,u1,rf_frame)", "flow(d1,c1,g1)", "flowKind(d1,downlink)",
              "carries(d1,payload_science)", "initialControl(rx1,rf_receiver)",
              "link(c1,rx1,d1,rf_frame)", "componentOf(exporter1,s1)",
              "func(exporter1,data_export)", "flow(export1,exporter1,c1)",
              "carries(export1,payload_science)"],
         yes=["attackerDataCopy(s1,accepted_data_export_command,store1)",
              "acceptedExportCommand(s1,u1)", "replaySubmitted(s1,u1)",
              "replayExportSubmitted(s1,u1)",
              "replayExportCaptured(s1,d1)", "impact(s1,'IMP-0007')"],
         no=["impact(s2,'IMP-0007')"]),
    dict(id="replay_missing_record", facts=BASE+["entryPoint(entry1)",
              "groundPath(entry1,store1,route1)", "initialControl(cred1,credential)",
              "credentialScope(cred1,store1,read)", "stores(store1,accepted_data_export_command,s1)",
              "componentOf(store1,gs1)", "groundRole(gs1,s1,primary)",
              "initialControl(tx1,rf_transmitter)", "link(tx1,c1,u1,rf_frame)",
              "flow(d1,c1,g1)", "flowKind(d1,downlink)", "carries(d1,payload_science)",
              "initialControl(rx1,rf_receiver)", "link(c1,rx1,d1,rf_frame)",
              "componentOf(exporter1,s1)", "func(exporter1,data_export)"],
         yes=[], no=["acceptedExportCommand(s1,u1)", "replayExportCaptured(s1,d1)",
                     "impact(s1,'IMP-0007')"]),
    dict(id="replay_export_missing_internal_path", facts=BASE+["entryPoint(entry1)",
              "groundPath(entry1,store1,route1)", "initialControl(cred1,credential)",
              "credentialScope(cred1,store1,read)", "stores(store1,accepted_data_export_command,s1)",
              "records(store1,u1,accepted_data_export_command)", "componentOf(store1,gs1)",
              "groundRole(gs1,s1,primary)", "initialControl(tx1,rf_transmitter)",
              "link(tx1,c1,u1,rf_frame)", "flow(d1,c1,g1)", "flowKind(d1,downlink)",
              "carries(d1,payload_science)", "initialControl(rx1,rf_receiver)",
              "link(c1,rx1,d1,rf_frame)", "componentOf(exporter1,s1)",
              "func(exporter1,data_export)"],
         yes=["replaySubmitted(s1,u1)"],
         no=["replayExportCaptured(s1,d1)", "impact(s1,'IMP-0007')"]),
    dict(id="generic_replay_not_export", facts=BASE+["capturedTraffic(s1,u1,command)",
              "initialControl(tx1,rf_transmitter)", "link(tx1,c1,u1,rf_frame)",
              "flow(d1,c1,g1)", "flowKind(d1,downlink)",
              "carries(d1,payload_science)", "initialControl(rx1,rf_receiver)",
              "link(c1,rx1,d1,rf_frame)", "componentOf(exporter1,s1)",
              "func(exporter1,data_export)", "flow(export1,exporter1,c1)",
              "carries(export1,payload_science)"],
         yes=["replaySubmitted(s1,u1)"],
         no=["replayExportSubmitted(s1,u1)", "replayExportCaptured(s1,d1)"]),
    dict(id="recon_credential_is_not_key", facts=["attackerDataCopy(s1,valid_credentials,store1)"],
         yes=["knowledge(s1,valid_credentials)"], no=["attackerKeyMaterial(s1)"]),
    dict(id="recon_copied_command_key", facts=["attackerDataCopy(s1,credential_key,store1)"],
         yes=["attackerKeyMaterial(s1)"], no=["attackerKeyMaterial(s2)"]),
]
CASES.extend(EXTRA_CASES)

# Physical adjacency alone supplies no verified relay route. The end-to-end
# generator tests separately check declared continuations and forwarders.
_relay_facts = [
    ("flow(cb1,c1,cdh1)", [
        "flow(cb1,c1,relay1)", "flow(cb2,relay1,cdh1)", "carries(cb2,command)", "componentOf(relay1,s1)"]),
    ("flow(pb1,cdh1,payload1)", [
        "flow(pb1,cdh1,relay2)", "flow(pb2,relay2,payload1)", "carries(pb2,command)", "componentOf(relay2,s1)"]),
]
for _label, _splits in [("before_cdh", _relay_facts[:1]), ("after_cdh", _relay_facts[1:]), ("both", _relay_facts)]:
    _facts = EM_KEY_PATH.copy()
    for _old, _new in _splits:
        _facts.remove(_old)
        _facts.extend(_new)
    CASES.append(dict(id="payload_relay_" + _label, facts=_facts,
                      yes=["persistentAccess(s1,credentialed_command)"], no=["lateralReach(s1,payload1)"]))

_ground_context = ["entryPoint(vpn1)", "asset(station1,ground_station)",
                   "componentOf(vpn1,station1)", "componentOf(management1,station1)"]
_vpn_flow = "flow(session1,vpn1,management1)"
_vpn_login = ["initialControl(cred1,credential)", "credentialScope(cred1,vpn1,login)"]
_vpn_scope = "groundSessionScope(cred1,vpn1,management1)"
_ground_move = ["groundCredentialMove(vpn1,management1)",
                "groundLateralReach(vpn1,management1)"]
for _name, _premises, _expected in [
    ("scoped", [_vpn_flow, *_vpn_login, _vpn_scope], True),
    ("only_arrow", [_vpn_flow], False),
    ("no_credential_possession", [_vpn_flow, "credentialScope(cred1,vpn1,login)", _vpn_scope], False),
    ("login_only", [_vpn_flow, *_vpn_login], False),
    ("other_account", [_vpn_flow, *_vpn_login,
                        "groundSessionScope(cred2,vpn1,management1)"], False),
    ("reversed", ["flow(session1,management1,vpn1)", *_vpn_login, _vpn_scope], False),
]:
    CASES.append(dict(id="ground_session_" + _name,
                      facts=_ground_context + _premises,
                      yes=_ground_move if _expected else [],
                      no=([] if _expected else _ground_move) + [
                          "lateralReach(station1,management1)",
                          "groundFoothold(management1,station1)",
                          "groundCommandAccess(management1,station1)"]))

CASED_GROUND = ["asset(turin,ground_station)", "asset(subscribers,user_segment)",
                "componentOf(turin_vpn,turin)", "componentOf(modem_management,turin)",
                "componentOf(customer_modem,subscribers)", "entryPoint(turin_vpn)",
                "flow(management_session,turin_vpn,modem_management)",
                "flow(modem_command,modem_management,customer_modem)",
                "carries(modem_command,command)",
                "initialControl(vpn_login,credential)",
                "credentialScope(vpn_login,turin_vpn,login)",
                "groundSessionScope(vpn_login,turin_vpn,modem_management)"]
CASED_GROUND_YES = ["authenticatedAt(vpn_login,turin_vpn)",
                    "groundCredentialMove(turin_vpn,modem_management)",
                    "groundLateralReach(turin_vpn,modem_management)",
                    "groundFoothold(modem_management,customer_modem)"]
CASES.append(dict(id="c1d_ground_only_lm_to_ia", facts=CASED_GROUND,
                  yes=CASED_GROUND_YES,
                  no=["lateralReach(turin,modem_management)",
                      "groundFoothold(modem_management,turin)",
                      "groundCommandAccess(modem_management,turin)"]))
CASES.append(dict(id="c1d_no_target_command_path",
                  facts=[fact for fact in CASED_GROUND if fact != "carries(modem_command,command)"],
                  yes=CASED_GROUND_YES[:3],
                  no=["groundFoothold(modem_management,customer_modem)",
                      "payloadStaged(customer_modem,modem_management)"]))

_mission_session = _ground_context + [_vpn_flow, *_vpn_login, _vpn_scope,
                                      "groundRole(station1,s1,primary)"]
CASES.append(dict(id="mission_ground_session_lm_to_existing_ia",
                  facts=_mission_session,
                  yes=_ground_move + ["lateralReach(s1,management1)",
                                      "groundFoothold(management1,s1)"],
                  no=["groundCommandAccess(management1,s1)"]))

_login_facts = ["entryPoint(entry1)", "groundPath(entry1,svc1,route1)",
                "initialControl(cred1,credential)", "credentialScope(cred1,svc1,login)", "componentOf(svc1,station1)"]
_mission_login = ["lateralReach(s1,svc1)", "groundFoothold(svc1,s1)"]
for _label, _mission, _matches in [
    ("no_mission", [], False), ("matched", ["groundRole(station1,s1,primary)"], True),
    ("other_station", ["groundRole(other_station,s1,primary)"], False),
]:
    CASES.append(dict(id="ground_service_login_" + _label, facts=_login_facts + _mission,
                      yes=_mission_login if _matches else [],
                      no=([] if _matches else _mission_login) + [
                          "groundReadAccess(svc1,s1)", "groundWriteAccess(svc1,s1)",
                          "groundCommandAccess(svc1,s1)"]))


_user_segment_route = [
    "asset(user_area,user_segment)",
    "componentOf(user_service,user_area)",
    "entryPoint(user_service)",
    "componentOf(mission_service,station_a)",
    "groundRole(station_a,sat_a,provider)",
    "carries(user_route,user_tasking)",
]
CASES.extend([
    dict(id="user_segment_ground_path", facts=_user_segment_route + [
        "groundPath(user_service,mission_service,user_route)"],
        yes=["initialAccess(sat_a,user_segment)"], no=[]),
    dict(id="user_segment_rf_link_is_not_ground_path", facts=_user_segment_route + [
        "link(user_service,mission_service,user_route,rf_frame)"],
        yes=[], no=["initialAccess(sat_a,user_segment)"]),
    dict(id="user_segment_wrong_data", facts=[fact for fact in _user_segment_route
                                              if fact != "carries(user_route,user_tasking)"] + [
        "groundPath(user_service,mission_service,user_route)",
        "carries(user_route,telemetry)"],
        yes=[], no=["initialAccess(sat_a,user_segment)"]),
])

_satellite_user_command = _user_segment_route + [
    "asset(sat_a,satellite)",
    "groundPath(user_service,mission_service,user_route)",
    "func(mission_service,user_task_forward)",
    "flow(uplink,mission_service,comms)", "flowKind(uplink,uplink)",
    "carries(uplink,command)", "componentOf(comms,sat_a)",
    "func(comms,command_receive)",
    "link(mission_service,comms,uplink,rf_frame)",
]
CASES.extend([
    dict(id="satellite_user_command_flood_preserved", facts=_satellite_user_command,
         yes=["initialAccess(sat_a,user_segment)", "flooding(sat_a,comms)"],
         no=["flooding(station_a,comms)"]),
    dict(id="satellite_user_command_flood_needs_rf_link",
         facts=[fact for fact in _satellite_user_command
                if fact != "link(mission_service,comms,uplink,rf_frame)"],
         yes=["initialAccess(sat_a,user_segment)"],
         no=["flooding(sat_a,comms)"]),
])


_user_request_ingress = [
    "entryPoint(user_device)",
    "componentOf(user_device,user_area)", "asset(user_area,user_segment)",
    "groundPath(user_device,control_service,route1)", "carries(route1,user_request)",
    "componentOf(control_service,ground_area)", "asset(ground_area,ground_service)",
    "func(control_service,control_plane_input)",
]
CASES.extend([
    dict(id="user_request_control_ingress", facts=_user_request_ingress,
         yes=["initialAccess(ground_area,user_segment)",
              "flooding(ground_area,control_service)"],
         no=["initialAccess(control_service,user_segment)",
             "impact(control_service,'IMP-0011')"]),
    dict(id="user_request_without_control_service",
         facts=[f for f in _user_request_ingress
                if f != "func(control_service,control_plane_input)"],
         yes=[], no=["initialAccess(ground_area,user_segment)",
                     "flooding(ground_area,control_service)"]),
    dict(id="user_request_wrong_route_content",
         facts=[f for f in _user_request_ingress if f != "carries(route1,user_request)"]
               + ["carries(route1,user_tasking)"],
         yes=[], no=["initialAccess(ground_area,user_segment)",
                     "flooding(ground_area,control_service)"]),
    dict(id="ground_flood_does_not_imply_satellite_effects",
         facts=_user_request_ingress + [
             "role(control_service,com)",
             "func(control_service,finite_command_queue)",
             "initialMode(ground_area,operational)",
             "componentOf(fdir,ground_area)", "func(fdir,watchdog_fdir)",
             "componentOf(store,ground_area)",
             "stores(store,event_log,ground_area)"],
         yes=["flooding(ground_area,control_service)"],
         no=["impact(ground_area,'IMP-0011')",
             "impact(ground_area,'IMP-0013')",
             "safeModeInduced(ground_area)",
             "evasionEffect(ground_area,log_overflow)"]),
])


def main() -> int:
    from satval_rules.inspect import parse
    import subprocess
    OUT.mkdir(parents=True, exist_ok=True)
    text = (ROOT / "satval_rules_v2.P").read_text(encoding="utf-8")
    for case in CASES:
        case["kind"] = "v2_semantic"
        (OUT / f"{case['id']}.P").write_text(xsb_program(text, case), encoding="utf-8")
        (OUT / f"{case['id']}.xsb").write_text(f"['/tmp/{case['id']}.P'],run.\n", encoding="ascii")
    files = [c["id"] for c in CASES]
    (OUT / "cases.txt").write_text("\n".join(files)+"\n", encoding="ascii", newline="\n")
    shell = "cp /audit/*.P /tmp/; while read name; do /root/XSB/bin/xsb --quietload < \"/audit/$name.xsb\"; done < /audit/cases.txt"
    cmd = ["docker", "run", "--rm", "--network", "none", "--mount",
           f"type=bind,source={OUT.resolve()},target=/audit,readonly", "wilbercui/mulval",
           "bash", "-lc", shell]
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
    log = result.stdout + "\n" + result.stderr
    (OUT / "xsb.log").write_text(log, encoding="utf-8")
    expected = sum(len(c["yes"])+len(c["no"]) for c in CASES)
    passes = log.count("PASS:")
    failures = [line for line in log.splitlines() if "FAIL:" in line or "++Error" in line or "Abort" in line]
    report = dict(case_count=len(CASES), expected_assertions=expected,
                  passed_assertions=passes, failures=failures,
                  returncode=result.returncode, passed=result.returncode == 0 and
                  passes == expected and not failures)
    (OUT / "verification.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
