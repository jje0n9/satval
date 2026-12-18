from copy import deepcopy
from pathlib import Path

from fastapi.testclient import TestClient

from satval_project import load_project
from satval_web.app import create_app
from satval_web.analysis import write_json
from satval_web.path_dfd import project_path
from satval_web.templates import space_example
from satval_web import dfd


def proof(records, edges=()):
    return {'proof_nodes': [dict(id=i, type=t, label=s) for i, t, s in records],
            'proof_edges': [{'from': a, 'to': b} for a, b in edges]}


def link_report(src='red_team', dst='sat_main', direction='uplink'):
    return {'links': [dict(**{'from': src, 'to': dst}, direction=direction, quality='frame',
                          link=f'linkCapable({src},{dst},{direction},frame)', windows=[], total_passes=1)]}


def test_only_exact_terminal_and_bus_proof_are_highlighted():
    p = space_example()
    for fact in ('componentOf(other_radio, sat_main).', 'hasRFReceiver(other_radio).'):
        p.add_fact(fact)
    dfd.prepare(p)
    before = deepcopy(p.to_dict())
    path = proof([
        (1, 'OR', 'compLinkCapable(red_team_sdr_tx,red_team,ttc,sat_main,uplink,phys)'),
        (2, 'LEAF', 'internalBusConnection(ttc,obc,can)'),
        (3, 'LEAF', 'internalBusConnection(obc,ttc,can)'),  # Wrong direction.
        (4, 'LEAF', 'internalBusConnection(adcs,obc,spi)'),  # Wrong protocol.
    ])
    result = project_path(p, path, link_report())
    flows = [f for f in result['graph']['flows'] if f['id'] in result['flow_ids']]
    assert {(f['source'], f['target']) for f in flows} == {('red_team_sdr_tx', 'ttc'), ('ttc', 'obc')}
    assert len(result['unmapped_connections']) == 2
    assert p.to_dict() == before


def test_host_only_contact_is_reported_without_guessing_a_terminal():
    p = space_example()
    result = project_path(p, proof([(1, 'LEAF', 'linkCapable(red_team,sat_main,uplink,frame)')]), link_report())
    assert result['flow_ids'] == []
    assert len(result['unmapped_connections']) == 1


def test_techniques_come_from_selected_rules_and_steps_follow_dependencies():
    p = space_example()
    path = proof([
        (1, 'OR', 'modifyOnBoardValues(red_team,obc)'),
        (2, 'AND', 'RULE 473 (EX-0012 Scoped operation applies to the supported target function)'),
        (3, 'OR', 'operationAccess(red_team,obc,modify_values)'),
        (4, 'AND', 'RULE 441 (Helper Controlled source may invoke permitted operations)'),
        (5, 'OR', 'execCode(ttc,radio_fw)'),
        (6, 'AND', 'RULE 467 (EX-0009 Reachable vulnerable service grants its actual execution role)'),
        (7, 'LEAF', 'vulExists(ttc,example_tc_parser_rce,ttc_tc_main,remoteExploit,execCode)'),
        (8, 'LEAF', 'internalBusConnection(ttc,obc,can)'),
    ])
    path['proof_edges'] = [{'from': a, 'to': b} for a, b in [(1,2),(2,3),(3,4),(4,5),(4,8),(5,6),(6,7)]]
    # Old proof display sometimes propagates a technique to a prerequisite.
    path['proof_nodes'][2]['sparta_id'] = 'EX-0014'
    result = project_path(p, path, {})
    assert [s['id'] for s in result['steps']] == [5, 3, 1]
    assert [s['techniques'] for s in result['steps']] == [['EX-0009'], [], ['EX-0012']]
    assert result['steps'][1]['depends_on'] == [5]
    assert result['steps'][1]['flow_ids'] == result['flow_ids']
    assert result['steps'][0]['flow_ids'] == []  # Code execution does not invent an RF edge.


def test_isl_exact_component_mapping():
    p = load_project(Path(__file__).resolve().parents[1]/'tests/fixtures/legacy/projects/e02.satval.json')
    dfd.prepare(p)
    path = proof([(1, 'OR', 'compLinkCapable(relay_isl_router,sat_relay,target_payload_gateway,sat_target,isl,frame)')])
    result = project_path(p, path, link_report('sat_relay', 'sat_target', 'isl'))
    used = [f for f in result['graph']['flows'] if f['id'] in result['flow_ids']]
    assert [(f['source'], f['target']) for f in used] == [('relay_isl_router', 'target_payload_gateway')]
    assert result['unmapped_connections'] == []


def test_path_api_uses_saved_model_and_never_recalculates_physics(tmp_path, monkeypatch):
    from satval_web import physical
    def forbidden(*args, **kwargs):
        raise AssertionError('Historical path must not rerun the physical generator')
    monkeypatch.setattr(physical, 'calculate', forbidden)
    p = space_example()
    p.diagram['nodes']['obc'].update(x=1234, label='Saved OBC')
    before = deepcopy(p.to_dict())
    folder = tmp_path/'runs'/('a'*32)
    (folder/'goal_1').mkdir(parents=True)
    write_json(folder/'project.json', p.to_dict())
    write_json(folder/'status.json', {'id': 'a'*32, 'state': 'completed'})
    write_json(folder/'results.json', {'paths': [{'id':'g1_p','source_id':'p','goal_id':'g1'}]})
    write_json(folder/'input_time_analysis.json', link_report())
    path = proof([(1,'OR','compLinkCapable(red_team_sdr_tx,red_team,ttc,sat_main,uplink,frame)')])
    path['path_id'] = 'p'
    write_json(folder/'goal_1/paths.json', {'paths':[path]})
    p.diagram['nodes']['obc'].update(x=9876, label='New OBC')
    client = TestClient(create_app(tmp_path/'projects', tmp_path/'runs'))
    response = client.get('/api/analyses/'+'a'*32+'/paths/g1_p')
    assert response.status_code == 200
    result = response.json()['dfd']
    obc = next(n for n in result['graph']['nodes'] if n['id']=='obc')
    assert obc['label'] == 'Saved OBC' and obc['position']['x'] == 1234
    assert len(result['flow_ids']) == 1
    import json
    assert json.loads((folder/'project.json').read_text(encoding='utf-8')) == before
