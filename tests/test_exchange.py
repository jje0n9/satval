from copy import deepcopy
import io
from pathlib import Path
import zipfile

from fastapi.testclient import TestClient
import pytest

from satval_project import Project, import_project, load_project
from satval_project.exchange import export_static, extract_metadata, conversion_report
from satval_web.app import create_app, import_files, view
from satval_web.editor import edit
from satval_web.physical import calculate, fingerprint, overlay, project_links
from satval_web.templates import space_example, analysis_example_layout

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize('name',['e01','e02'])
def test_editor_exports_and_reimports_visuals_and_exact_static(name,tmp_path):
    p=load_project(ROOT/f'tests/fixtures/legacy/projects/{name}.satval.json')
    initial=p.static_text(); view(p)
    asset=p.graph()['nodes'][-1]['id']
    p=edit(p,{'type':'update_node','id':asset,'label':'표시 이름 / 사용자 정의'})
    p=edit(p,{'type':'boundary','label':'표시용 경계','x':2000,'y':2000,'width':500,'height':300})
    client=TestClient(create_app(tmp_path/'saved'))
    result=client.post('/api/project/export',json={'project':p.to_dict()})
    assert result.status_code==200
    with zipfile.ZipFile(io.BytesIO(result.content)) as archive:
        files=[{'name':name,'text':archive.read(name).decode()} for name in ('static.P','scenario.yaml')]
    response=client.post('/api/project/import',json={'files':files})
    assert response.status_code==200
    imported=Project.from_dict(response.json()['project'])
    assert imported.static_text()==initial
    assert imported.name==p.name
    assert imported.scenario==p.scenario
    assert imported.diagram==p.diagram
    assert imported.analysis==p.analysis
    assert imported.graph()==p.graph()


def test_logical_and_scenario_flows_export_without_opt_out_and_roundtrip(tmp_path):
    p=space_example();client=TestClient(create_app(tmp_path))
    before=p.static_text()
    assert conversion_report(p)['logical_count']==2
    assert conversion_report(p)['scenario_count']==2
    assert conversion_report(p)['static_count']==8
    assert conversion_report(p)['unmapped_count']==0
    result=client.post('/api/project/export',json={'project':p.to_dict()})
    assert result.status_code==200
    with zipfile.ZipFile(io.BytesIO(result.content)) as archive:
        restored=import_files([{'name':n,'text':archive.read(n).decode()} for n in ('static.P','scenario.yaml')])
    assert restored.graph()==p.graph()
    assert restored.diagram['boundaries']==p.diagram['boundaries']
    assert restored.static_text()==before
    assert restored.extensions==p.extensions
    assert not any(f.get('analysis_excluded') for f in restored.diagram['flows'])
    assert all(f['status'] in {'static','logical','scenario'} for f in conversion_report(restored)['flows'])


def test_flow_creation_modification_reconnection_deletion_and_reverse_source():
    p=space_example()
    f=next(f for f in p.graph()['flows'] if f['source']=='ttc' and f['target']=='obc')
    p=edit(p,{'type':'update_flow','id':f['id'],'source':'ttc','target':'obc','kind':'internal_bus','protocol':'can','label':'제어 명령'})
    flow=next(f for f in p.graph()['flows'] if f['source']=='ttc' and f['target']=='obc')
    fid=flow['id']
    assert 'internalBusConnection(ttc, obc, can).' in p.static_text()
    p=edit(p,{'type':'update_flow','id':fid,'source':'ttc','target':'obc','kind':'internal_bus','protocol':'spacewire','label':'제어 명령'})
    assert any(f['id']==fid and f['arguments']==['spacewire'] for f in p.graph()['flows'])
    p=edit(p,{'type':'reconnect_flow','id':fid,'source':'ttc','target':'flight_sw'})
    assert 'internalBusConnection(ttc, flight_sw, spacewire).' in p.static_text()
    p=edit(p,{'type':'static_source','text':p.static_text().replace('internalBusConnection(ttc, flight_sw, spacewire).','internalBusConnection(ttc, flight_sw, can).')})
    assert next(f for f in p.graph()['flows'] if f['id']==fid)['arguments']==['can']
    assert p.diagram['flow_metadata'][fid]['label']=='제어 명령'
    p=edit(p,{'type':'delete_flow','id':fid})
    assert 'internalBusConnection(ttc,' not in p.static_text()


def test_standalone_network_endpoints_and_capability_assets_are_recovered():
    p=Project('test')
    p.add_fact('hacl(operator, server, tcp, 443).')
    p.add_fact('hasOperatingSystem(worker).')
    assert {n['id'] for n in p.graph()['nodes']}=={'operator','server','worker'}


def test_comment_metadata_never_overwrites_external_fact_edits():
    p=space_example()
    text=export_static(p).replace('modifiableOnBoardValues(obc).','hasAuditLog(obc).')
    updated=edit(p,{'type':'static_source','text':text})
    assert 'modifiableOnBoardValues(obc).' not in updated.static_text()
    assert 'hasAuditLog(obc).' in updated.static_text()
    assert len(updated.graph()['flows'])==12


def test_source_removes_goal_and_changes_containment_without_stale_visual_semantics():
    p=space_example()
    text=p.static_text().replace('componentOf(ttc, sat_main).', 'componentOf(ttc, mission_gs).')
    text=text.replace('attackGoal(modifyOnBoardValues(red_team, obc)).', '')
    updated=edit(p, {'type':'static_source','text':text})
    result=view(updated)
    ttc=next(n for n in result['graph']['nodes'] if n['id']=='ttc')
    assert ttc['parent_id']==ttc['visual_parent_id']=='mission_gs'
    assert not any(n['target'] for n in result['graph']['nodes'])
    assert not updated.goals
    assert 'componentOf(ttc, mission_gs).' in updated.static_text()


@pytest.mark.parametrize('name',['e01','e02'])
def test_example_layout_preserves_facts_and_spatial_containment(name):
    p=load_project(ROOT/f'tests/fixtures/legacy/projects/{name}.satval.json')
    before=p.static_text();scenario=deepcopy(p.scenario)
    analysis_example_layout(p,name)
    for n in view(p)['graph']['nodes']:
        if n.get('parent_id'):
            assert n['parent_id']==n['visual_parent_id']
    assert p.static_text()==before and p.scenario==scenario


def test_annotation_requires_boolean_opt_out():
    p=space_example(); p.diagram['flows'][0]['analysis_excluded']='false'
    with pytest.raises(ValueError,match='analysis_excluded must be boolean'):
        Project.from_dict(p.to_dict())


def test_physical_overlay_uses_terminals_and_reports_missing_terminals():
    p=load_project(ROOT/'tests/fixtures/legacy/projects/e01.satval.json')
    report={'links':[{'from':'red_team','to':'sat_main','direction':'uplink','quality':'frame','link':'linkCapable(red_team, sat_main, uplink, frame)','windows':[]},
                     {'from':'mission_gs','to':'sat_main','direction':'uplink','quality':'frame','link':'linkCapable(mission_gs, sat_main, uplink, frame)','windows':[]}]}
    before=p.to_dict();result=project_links(p,report);flows=result['flows']
    # Only the attacker's transmitter can originate an uplink; its receive-only
    # SDR must not produce a second apparent injection path.
    assert len(flows)==1
    assert flows[0]['source']=='red_team_sdr_tx'
    assert all(f['origin']=='computed' for f in flows)
    assert sum(f['component_level'] for f in flows)==1
    assert result['unmapped_links'][0]['missing_hosts']==['mission_gs']
    assert result['unmapped_links'][0]['evidence']['facts']==['linkCapable(mission_gs, sat_main, uplink, frame).']
    assert all(f['target']=='ttc_rf_frontend_module' for f in flows)
    assert p.to_dict()==before
    key=fingerprint(p)
    clone=Project.from_dict(p.to_dict())
    clone.scenario['entities']['attacker']['location']['alt_m']=int(clone.scenario['entities']['attacker']['location']['alt_m'])
    assert fingerprint(clone)==key
    p.diagram['nodes']['red_team']['x']=10000
    assert fingerprint(p)==key
    p.scenario['time']['end_utc']='2026-05-14T13:00:00Z'
    assert fingerprint(p)!=key


def test_standalone_attacker_connects_to_ttc_but_never_to_isl_only_component():
    p=load_project(ROOT/'tests/fixtures/legacy/projects/e02.satval.json')
    for statement in list(p.facts):
        if statement.fact.signature=='componentOf/2' and statement.fact.arguments[1]=='red_team':
            p.remove_fact(statement.id)
    view(p)
    result=calculate(p)
    assert any(f['source']=='red_team' and f['target']=='relay_rf_frontend' and not f['component_level']
               and f['derived_fact'] is None for f in result['flows'])
    assert not any(f['kind']=='rf' and f['target']=='target_payload_gateway' for f in result['flows'])
    assert all(f['source'] not in {'sat_relay','sat_target'} and f['target'] not in {'sat_relay','sat_target'} for f in result['flows'])
    assert any('sat_target' in link['missing_hosts'] for link in result['unmapped_links'])


@pytest.mark.parametrize('name',['e01','e02'])
def test_real_physical_preview_produces_rf_and_isl_without_changing_static(name,tmp_path):
    p=load_project(ROOT/f'tests/fixtures/legacy/projects/{name}.satval.json');before=p.to_dict()
    result=calculate(p,tmp_path/'cache')
    assert result['flows'] and all(f['origin']=='computed' for f in result['flows'])
    assert any(f['kind']=='rf' for f in result['flows'])
    if name=='e02':
        assert any(f['source']=='relay_isl_router' and f['target']=='target_payload_gateway' and f['kind']=='isl' for f in result['flows'])
    assert calculate(p,tmp_path/'cache')==result
    assert p.to_dict()==before


def test_computed_rf_isl_routes_roundtrip_without_changing_analysis():
    p=load_project(ROOT/'tests/fixtures/legacy/projects/e02.satval.json'); view(p)
    before=p.static_text();scenario=deepcopy(p.scenario);physical=calculate(p)
    selected=[next(f for f in physical['flows'] if f['kind']=='rf' and f['component_level']),
              next(f for f in physical['flows'] if f['kind']=='isl')]
    for i,flow in enumerate(selected):
        p=edit(p,{'type':'flow_route','id':flow['id'],'offset':{'x':30+i,'y':-80-i}})
    assert p.static_text()==before and p.scenario==scenario
    assert calculate(p)==physical
    restored=edit(p,{'type':'static_source','text':export_static(p)})
    assert restored.diagram['flow_metadata']==p.diagram['flow_metadata']
    assert restored.static_text()==before and calculate(restored)==physical
    for flow in selected:
        fid=flow['id']
        with pytest.raises(ValueError,match='연결을 찾을 수 없습니다'):
            edit(p,{'type':'reconnect_flow','id':fid,'source':flow['target'],'target':flow['source']})
        p=edit(p,{'type':'flow_route','id':fid,'offset':None})
        assert 'route_offset' not in p.diagram['flow_metadata'][fid]
    with pytest.raises(ValueError,match='계산된 연결이 변경되었습니다'):
        edit(p,{'type':'flow_route','id':'physical_missing','offset':{'x':0,'y':10}})
