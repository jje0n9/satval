from copy import deepcopy
import io
import json
from pathlib import Path
import zipfile

from fastapi.testclient import TestClient
import pytest
import yaml

from satval_project import load_project, Project
from satval_web.app import create_app, import_files
from satval_web.editor import edit, new_project
from satval_project.exchange import extract_metadata

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def project():
    return load_project(ROOT / 'tests/fixtures/legacy/projects/e01.satval.json')


@pytest.fixture
def client(tmp_path):
    return TestClient(create_app(tmp_path / 'saved'))


def test_component_mode_edits_are_independent_and_roundtrip(project):
    from satval_project.exchange import export_static

    p = edit(project, {'type': 'add_node', 'kind': 'scientific_payload', 'id': 'camera', 'parent_id': 'sat_main'})
    p = edit(p, {'type': 'operating_mode', 'id': 'sat_main', 'mode': 'safe'})
    modes = {n['id']: n.get('operating_mode') for n in p.graph()['nodes']}
    assert modes['camera'] == modes['ttc_rf_frontend_module'] == ''
    p.add_fact("operatingMode('camera', 'nominal').")
    p = edit(p, {'type': 'operating_mode', 'id': 'camera', 'mode': 'safe'})
    p = edit(p, {'type': 'operating_mode', 'id': 'ttc_rf_frontend_module', 'mode': 'test'})
    restored = import_files([{'name': 'static.P', 'text': export_static(p)}])
    modes = {n['id']: n.get('operating_mode') for n in restored.graph()['nodes']}
    assert (modes['camera'], modes['sat_main'], modes['ttc_rf_frontend_module']) == ('safe', 'safe', 'test')
    cleared = edit(restored, {'type': 'operating_mode', 'id': 'camera', 'mode': ''})
    remaining = [s.fact.arguments for s in cleared.facts if s.fact.predicate == 'operatingMode']
    assert sorted(remaining) == [['sat_main', 'safe'], ['ttc_rf_frontend_module', 'test']]
    with pytest.raises(ValueError):
        edit(cleared, {'type': 'operating_mode', 'id': 'camera', 'mode': 'invalid'})


def test_diagram_nodes_and_physical_intent_survive_roundtrip(project):
    original = project.static_text()
    p = edit(project, {'type':'add_node','id':'processor','kind':'process','x':42,'y':98})
    p = edit(p, {'type':'add_flow','source':'processor','target':'sat_main','kind':'rf','label':'명령'})
    assert p.static_text() == original
    assert 'linkCapable' not in p.static_text()
    restored = Project.from_dict(p.to_dict())
    assert restored.graph() == p.graph()
    assert {i.code for i in restored.validate()} >= {'diagram_only_node','design_flow'}
    p = edit(p, {'type':'update_node','id':'processor','parent_id':'sat_main'})
    assert 'componentOf(processor, sat_main).' in p.static_text()


def test_flow_update_remains_loadable_and_transactional(project):
    p = edit(project, {'type':'add_flow','source':'sat_main','target':'red_team','kind':'network_access','protocol':'tcp','port':443})
    fid = p.graph()['flows'][-1]['id']
    p = edit(p, {'type':'update_flow','id':fid,'source':'red_team','target':'sat_main','kind':'internal_bus','protocol':'can'})
    assert Project.from_dict(p.to_dict()).graph() == p.graph()
    before = p.to_dict()
    with pytest.raises(ValueError):
        edit(p, {'type':'update_flow','id':p.graph()['flows'][-1]['id'],'source':'red_team','target':'missing','kind':'rf'})
    assert p.to_dict() == before


def test_delete_cascades_facts_goals_flows_and_boundary_members(project):
    p = edit(project, {'type':'boundary','members':['sat_main','red_team']})
    p = edit(p, {'type':'add_flow','kind':'rf','source':'red_team','target':'sat_main'})
    p = edit(p, {'type':'delete_node','id':'sat_main'})
    assert {n['id'] for n in p.graph()['nodes']} == {'red_team','mission_gs','red_team_sdr_rx','red_team_sdr_tx'}
    assert not p.graph()['flows']
    assert not p.goals
    assert not p.analysis['target_ids']
    assert p.diagram['boundaries'][0]['members'] == ['red_team']


def test_parent_cycle_rejected_without_change(project):
    before = project.to_dict()
    with pytest.raises(ValueError):
        edit(project, {'type':'update_node','id':'sat_main','parent_id':'ttc_rf_frontend_module'})
    assert project.to_dict() == before


def test_label_change_does_not_reorder_facts(project):
    before = project.static_text()
    p = edit(project, {'type':'update_node','id':'ttc_rf_frontend_module','label':'무선 장치','parent_id':'sat_main'})
    assert p.static_text() == before


def test_physical_draft_settings_preserve_unmanaged_fields(project):
    config = next(n for n in project.graph()['nodes'] if n['id']=='sat_main')['physical']
    config['extension'] = {'keep': True}
    config['orbit']['tle']['line1'] = ''
    p = edit(project, {'type':'physical','id':'sat_main','config':config})
    assert next(n for n in p.graph()['nodes'] if n['id']=='sat_main')['physical']['extension']=={'keep':True}
    assert any(i.code=='missing_tle' for i in p.validate())


def test_entry_and_target_changes_are_explicit(project):
    p=edit(project, {'type':'entry','id':'mission_gs'})
    assert p.entries==['mission_gs']
    p=edit(p, {'type':'target','id':'mission_gs'})
    assert not p.goals
    p=edit(p, {'type':'target','id':'mission_gs','goal':'modifyOnBoardValues(red_team, mission_gs)'})
    assert p.goals[0].arguments==['modifyOnBoardValues(red_team, mission_gs)']


def test_draft_save_restore_and_export_validation(client):
    draft=client.post('/api/project/new',json={'name':'초안'}).json()
    assert any(i['severity']=='error' for i in draft['issues'])
    result=client.post('/api/saved',json={'project':draft['project']})
    assert result.status_code==200
    identifier=result.json()['id']
    assert client.get('/api/saved/'+identifier).json()==draft
    assert client.post('/api/project/export',json={'project':draft['project']}).status_code==422
    assert client.post('/api/saved',json={'id':'../../outside','project':draft['project']}).status_code==400


@pytest.mark.parametrize('name',['e01','e02'])
def test_export_keeps_legacy_inputs_and_saved_layout(client,name):
    result=client.get('/api/examples/'+name)
    assert result.status_code==200
    payload=result.json()['project']
    original=load_project(ROOT/f'tests/fixtures/legacy/projects/{name}.satval.json')
    exported=client.post('/api/project/export',json={'project':payload})
    assert exported.status_code==200
    with zipfile.ZipFile(io.BytesIO(exported.content)) as archive:
        source, metadata = extract_metadata(archive.read('static.P').decode())
        assert source==original.static_text()
        assert metadata['diagram']==payload['diagram']
        assert yaml.safe_load(archive.read('scenario.yaml'))==original.scenario
        assert json.loads(archive.read('project.satval.json'))==payload


def test_uploaded_includes_only_read_uploaded_texts():
    base=ROOT/'tests/fixtures/legacy/e01_rf_replay_from_scratch'
    files=[{'name':p.name,'text':p.read_text(encoding='utf-8')} for p in [base/'static.P',base/'scenario.yaml',*(ROOT/'tests/fixtures/legacy/common').glob('*.yaml')]]
    imported=import_files(files)
    original=load_project(ROOT/'tests/fixtures/legacy/projects/e01.satval.json')
    assert imported.scenario==original.scenario
    assert imported.static_text()==original.static_text()
    files=[{'name':'static.P','text':'attacker(a).'}, {'name':'scenario.yaml','text':'include:\n  attacker: C:/Windows/win.ini\n'}]
    with pytest.raises(ValueError,match='include'):
        import_files(files)


def test_api_rejects_foreign_origin_and_malformed_documents(client,project):
    assert client.post('/api/saved',json={'project':project.to_dict()},headers={'Origin':'https://example.org'}).status_code==403
    assert client.post('/api/project/view',json={'project':{'schema_version':9}}).status_code==422
    assert client.post('/api/project/edit',json={'project':project.to_dict(),'operation':{'type':'unknown'}}).status_code==422
    assert client.post('/api/project/edit',json={'project':project.to_dict(),'operation':{'type':'fact','predicate':'linkCapable','arguments':['a','b','uplink','ok']}}).status_code==422


def test_trust_boundary_layout_roundtrip(project):
    p=edit(project,{'type':'boundary','label':'위성 영역','members':['sat_main'],'x':12,'y':25,'width':700,'height':400})
    boundary_id=p.diagram['boundaries'][0]['id']
    p=edit(p,{'type':'layout','positions':{'sat_main':{'x':123,'y':234},boundary_id:{'x':90,'y':100}},'viewport':{'x':55,'y':88,'zoom':.75}})
    assert p.diagram['boundaries'][0]['x']==90
    assert Project.from_dict(p.to_dict()).graph()==p.graph()
    with pytest.raises(ValueError):
        edit(p,{'type':'boundary','width':-1})


@pytest.mark.parametrize('diagram', [
    {'nodes': {'bad id': {'model_node': True}}},
    {'nodes': {'asset': {'x': 'not a coordinate'}}},
    {'boundaries': [None]},
    {'boundaries': [{'id': 'boundary', 'members': [3]}]},
    {'viewport': {'zoom': -1}},
    {'flows': [{'id':'f','source':'a','target':'b','kind':'rf','origin':'declared'}]},
])
def test_invalid_diagram_is_reported_without_server_error(client,project,diagram):
    payload=project.to_dict()
    payload['diagram']=diagram
    assert client.post('/api/project/view',json={'project':payload}).status_code==422


def test_radio_template_has_explicit_parent_and_no_invented_physics(project):
    p=edit(project,{'type':'add_node','id':'extra_radio','kind':'radio','parent_id':'sat_main'})
    signatures={s.fact.render() for s in p.facts if 'extra_radio' in s.fact.arguments}
    assert signatures=={'componentOf(extra_radio, sat_main)','hasRFReceiver(extra_radio)',
                        'hasRFTransmitter(extra_radio)','componentRole(extra_radio, ttc)',
                        'rfEndpoint(extra_radio, uplink)','rfEndpoint(extra_radio, downlink)'}
    assert p.scenario==project.scenario


def test_old_boundary_without_layout_receives_view_defaults(project):
    project.diagram['boundaries']=[{'id':'legacy','label':'보존할 경계','members':['sat_main']}]
    restored=Project.from_dict(project.to_dict())
    boundary=restored.graph()['boundaries'][0]
    assert (boundary['width'],boundary['height'])==(600,360)
    assert restored.to_dict()==project.to_dict()
