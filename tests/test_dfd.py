from copy import deepcopy

import pytest

from satval_web import dfd
from satval_web.editor import edit, new_project
from satval_web.templates import space_example
from satval_web.app import view
from satval_project import Project


def fixture():
    p=new_project()
    p=edit(p,{'type':'add_node','id':'sat_a','kind':'satellite','x':0,'y':0})
    p=edit(p,{'type':'add_node','id':'sat_b','kind':'satellite','x':800,'y':0})
    p=edit(p,{'type':'add_node','id':'worker','kind':'process','x':40,'y':100,'spatial':True})
    return p


def parent(p,asset='worker'):
    return next(n for n in p.graph()['nodes'] if n['id']==asset).get('parent_id')


def test_onboard_functions_follow_the_provider_through_edit_move_and_export():
    from satval_project.exchange import export_static, replace_static
    from satval_web.onboard import function_rows

    def inventory(p):
        return {(sat, comp, func) for sat, comp, func, _ in function_rows(p)}

    p = fixture()
    for asset, template in [('adcs_a', 'adcs'), ('relay_a', 'isl_router'), ('obc_a', 'cdh')]:
        p = edit(p, dict(type='add_node', id=asset, kind=template, parent_id='sat_a'))
    assert inventory(p) == {('sat_a', 'adcs_a', 'pointing'), ('sat_a', 'relay_a', 'relay')}
    p = edit(p, dict(type='onboard_function', id='obc_a', function='data_export', enabled=True))
    p = edit(p, dict(type='onboard_function', id='obc_a', function='data_export', enabled=True))
    assert len(list(function_rows(p))) == 3
    p = edit(p, dict(type='onboard_function', id='adcs_a', function='pointing', enabled=False))
    p = edit(p, dict(type='update_node', id='relay_a', parent_id='obc_a'))
    p = edit(p, dict(type='update_node', id='obc_a', parent_id='sat_b'))
    expected = {('sat_b', 'obc_a', 'data_export'), ('sat_b', 'relay_a', 'relay')}
    assert inventory(p) == expected
    p = replace_static(p, export_static(p))
    assert inventory(p) == expected
    assert {n['id']: n.get('onboard_functions') for n in dfd.project_graph(p)['nodes']}['relay_a'] == ['relay']
    p = edit(p, dict(type='update_node', id='obc_a', parent_id=None))
    assert not inventory(p)
    with pytest.raises(ValueError, match='satellite component'):
        edit(p, dict(type='onboard_function', id='obc_a', function='tasking', enabled=True))
    p = edit(p, dict(type='update_node', id='obc_a', parent_id='sat_b'))
    assert inventory(p) == expected
    p = edit(p, dict(type='delete_node', id='obc_a'))
    assert not inventory(p)


def test_spatial_drop_creates_only_a_scoped_onboard_function():
    p = fixture()
    p = edit(p, dict(type='add_node', id='adcs_b', kind='adcs', x=850, y=100, spatial=True))
    assert 'onboardFunction(sat_b, adcs_b, pointing).' in p.static_text()
    p = edit(p, dict(type='layout', spatial=True, positions={'adcs_b': {'x': 220, 'y': 170}}))
    assert 'onboardFunction(sat_a, adcs_b, pointing).' in p.static_text()
    assert 'onboardFunction(sat_b, adcs_b, pointing).' not in p.static_text()
    assert 'effectCondition(' not in p.static_text()
    assert 'operationGrant(' not in p.static_text()


def test_onboard_function_round_trip_through_editor_api(tmp_path):
    from fastapi.testclient import TestClient
    from satval_web.app import create_app

    client = TestClient(create_app(tmp_path))
    assert set(client.get('/api/bootstrap').json()['onboard_functions']) == {
        'data_export', 'relay', 'fault_response', 'tasking', 'pointing'}
    result = client.post('/api/project/edit', json={'project': space_example().to_dict(), 'operation': {
        'type': 'onboard_function', 'id': 'obc', 'function': 'fault_response', 'enabled': True}})
    assert result.status_code == 200
    edited = result.json()
    fact = 'onboardFunction(sat_main, obc, fault_response).'
    assert edited['static_text'].count(fact) == 1
    for key in ['static_text', 'static_export_text']:
        response = client.post('/api/project/import', json={
            'files': [{'name': 'static.P', 'text': edited[key]}]})
        assert response.status_code == 200
        reopened = response.json()
        assert reopened['static_text'] == edited['static_text']
        obc = next(n for n in reopened['graph']['nodes'] if n['id'] == 'obc')
        assert obc['onboard_functions'] == ['fault_response']


def test_drop_in_between_and_out_of_regions_changes_facts():
    p=fixture()
    assert parent(p)=='sat_a'
    p=edit(p,{'type':'layout','spatial':True,'positions':{'worker':{'x':850,'y':100}}})
    assert parent(p)=='sat_b'
    assert 'componentOf(worker, sat_b).' in p.static_text()
    assert 'componentOf(worker, sat_a).' not in p.static_text()
    p=edit(p,{'type':'layout','spatial':True,'positions':{'worker':{'x':1450,'y':100}}})
    assert parent(p) is None
    assert next(n for n in p.graph()['nodes'] if n['id']=='worker')
    assert not p.graph()['flows']  # Geometry never creates data flows.


def test_nested_trust_regions_are_visual_not_physical_parents():
    p=fixture()
    p=edit(p,{'type':'boundary','id':'trust_zone','x':20,'y':70,'width':250,'height':240,'label':'실행 영역','spatial':True})
    graph=dfd.project_graph(p)
    assert next(n for n in graph['nodes'] if n['id']=='worker')['visual_parent_id']=='trust_zone'
    assert graph['boundaries'][0]['visual_parent_id']=='sat_a'
    assert graph['boundaries'][0]['members']==['worker']
    assert parent(p)=='sat_a'
    assert 'trust_zone' not in p.static_text()


def test_parent_move_translates_nested_regions_and_nodes_once():
    p=fixture()
    p=edit(p,{'type':'boundary','id':'zone','x':20,'y':70,'width':250,'height':240,'spatial':True})
    before=p.static_text()
    p=edit(p,{'type':'layout','spatial':True,'positions':{'sat_a':{'x':100,'y':500}}})
    assert p.diagram['nodes']['worker']['x']==140
    assert p.diagram['nodes']['worker']['y']==600
    assert p.diagram['boundaries'][0]['x']==120
    assert p.diagram['boundaries'][0]['y']==570
    assert p.static_text()==before


def test_moving_inner_region_to_another_asset_reparents_contents():
    p=fixture()
    p=edit(p,{'type':'boundary','id':'zone','x':20,'y':70,'width':250,'height':240,'spatial':True})
    p=edit(p,{'type':'layout','spatial':True,'positions':{'zone':{'x':820,'y':70}}})
    assert p.diagram['nodes']['worker']['x']==840
    assert parent(p)=='sat_b'


def test_region_resize_cannot_clip_children_and_failure_is_atomic():
    p=fixture()
    original=p.to_dict()
    with pytest.raises(ValueError,match='outside the boundary'):
        edit(p,{'type':'container_resize','id':'sat_a','width':220,'height':180})
    assert p.to_dict()==original
    p=edit(p,{'type':'container_resize','id':'sat_a','width':700,'height':600})
    assert p.diagram['nodes']['worker']['x']==40


def test_migration_preserves_legacy_engine_inputs():
    from pathlib import Path
    from satval_project import load_project
    for name in ('e01','e02'):
        p=load_project(Path(__file__).resolve().parents[1]/f'tests/fixtures/legacy/projects/{name}.satval.json')
        static,scenario=p.static_text(),deepcopy(p.scenario)
        dfd.prepare(p)
        assert p.static_text()==static and p.scenario==scenario
        boxes=dfd.rectangles(p)
        for node in p.graph()['nodes']:
            if node.get('parent_id'):
                assert dfd.contains(boxes[node['parent_id']],boxes[node['id']])
        saved=p.to_dict();dfd.prepare(p);assert p.to_dict()==saved


def test_dfd_example_is_editable_and_flow_crossings_are_derived():
    p=space_example()
    assert not [i for i in p.validate() if i.severity=='error']
    graph=dfd.project_graph(p)
    assert all(n['visual_parent_id'] for n in graph['nodes'] if n.get('parent_id'))
    uplink=next(f for f in graph['flows'] if f['source']=='ground_radio' and f['target']=='ttc')
    assert set(uplink['crosses_boundaries'])=={'mission_gs','sat_main'}
    assert 'linkCapable' not in p.static_text()
    assert view(Project.from_dict(p.to_dict()))==view(p)


def test_flow_label_is_saved_separately_from_declared_fact():
    p=fixture()
    p=edit(p,{'type':'add_flow','source':'worker','target':'sat_b','kind':'internal_bus','protocol':'can','label':'제어 명령'})
    flow=dfd.project_graph(p)['flows'][0]
    assert flow['label']=='제어 명령'
    assert 'internalBusConnection(worker, sat_b, can).' in p.static_text()
    assert dfd.project_graph(Project.from_dict(p.to_dict()))['flows'][0]['label']=='제어 명령'
