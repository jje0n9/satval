from copy import deepcopy
import csv
import json
from pathlib import Path
from threading import Event
import time
import zipfile

from fastapi.testclient import TestClient
import pytest

from satval_project import load_project
from satval_project.prolog import parse_document
from satval_web.analysis import (
    AnalysisBusy, AnalysisInputError, JobManager, build_results, check_input,
    fingerprint, options_for, read_json, write_json,
)
from satval_web.app import create_app

ROOT = Path(__file__).resolve().parents[1]

@pytest.fixture
def project():
    return load_project(ROOT/'tests/fixtures/legacy/projects/e01.satval.json')


@pytest.mark.parametrize('source,code', [
    (':- shell(touch).', 'executable_source'),
    ('execCode(ttc_rf_frontend_module,root).', 'unsupported_input'),
    ('initialExecution(red_team,ttc_rf_frontend_module,role(X)).', 'non_ground_input'),
    ('attackGoal(shell(command)).', 'unknown_goal'),
    ('rfEndpoint(ttc_rf_frontend_module,isl).', 'rf_direction'),
])
def test_execution_rejects_unsafe_or_semantically_bypassing_inputs(project, source, code):
    project.statements.extend(parse_document(source))
    with pytest.raises(AnalysisInputError) as error:
        check_input(project, (ROOT/'SatVAL_rules.P').read_text())
    assert code in {i['code'] for i in error.value.issues}


def test_missing_goal_blocks_execution_before_any_job_is_created(project,tmp_path):
    project.statements=[s for s in project.statements if not(s.fact and s.fact.predicate=='attackGoal')]
    client=TestClient(create_app(tmp_path/'saved',tmp_path/'runs'))
    response=client.post('/api/analyses',json={'project':project.to_dict()})
    assert response.status_code==422
    assert any(i['code']=='missing_goal' for i in response.json()['issues'])
    assert not list((tmp_path/'runs').glob('*/status.json'))


def test_logical_flow_does_not_block_execution_or_invent_connectivity(tmp_path, monkeypatch):
    from satval_web.templates import space_example
    from satval_web.editor import edit
    from satval_project.exchange import conversion_report
    project=edit(space_example(), {'type':'add_flow', 'source':'red_team_sdr_tx',
        'target':'obc', 'kind':'data_flow', 'label':'아직 구체화하지 않은 흐름'})
    before=deepcopy(project.to_dict())
    def finish(self, job_id, *args):
        self.update(job_id, state='completed')
        with self.lock: self.active=None; self.events.pop(job_id, None)
    monkeypatch.setattr(JobManager, 'execute', finish)
    client=TestClient(create_app(tmp_path/'saved',tmp_path/'runs'))
    response=client.post('/api/analyses',json={'project':project.to_dict()})
    assert response.status_code==202
    assert project.to_dict()==before
    assert conversion_report(project)['logical_count']==3
    text=(tmp_path/'runs'/response.json()['id']/'static.P').read_text()
    assert 'hacl(red_team_sdr_tx, obc' not in text
    assert 'internalBusConnection(red_team_sdr_tx, obc' not in text
    assert 'execCode(ttc, radio_fw).' not in text


@pytest.mark.parametrize('limit',[0,5001,True,'1000'])
def test_enumeration_limits_are_bounded(limit):
    with pytest.raises(ValueError): options_for({'max_paths':limit})


def test_result_identity_ignores_layout_but_detects_semantic_changes(project):
    original=fingerprint(project)
    project.diagram['nodes']['ttc_rf_frontend_module']={'x':900,'y':200}
    assert fingerprint(project)==original
    project.scenario['time']['step_seconds']+=1
    assert fingerprint(project)!=original
    project.scenario['time']['step_seconds']-=1
    project.add_fact('codeActivationPrivilege(ttc_rf_frontend_module,user).')
    assert fingerprint(project)!=original


def test_analysis_identity_detects_logical_coverage_changes(project):
    from satval_web.editor import edit
    original=fingerprint(project)
    updated=edit(project, {'type':'add_flow','source':'red_team_sdr_tx',
        'target':'ttc_rf_frontend_module','kind':'data_flow','label':'design intent'})
    assert updated.static_text()==project.static_text()
    assert fingerprint(updated)!=original


def test_snapshot_cancellation_and_busy_execution_are_consistent(project,tmp_path,monkeypatch):
    entered=Event();finished=Event()
    def fake_execute(self,job_id,snapshot,goals,options,event):
        self.update(job_id,state='running')
        entered.set()
        event.wait(5)
        self.update(job_id,state='cancelled')
        with self.lock: self.active=None;self.events.pop(job_id,None)
        finished.set()
    monkeypatch.setattr(JobManager,'execute',fake_execute)
    jobs=JobManager(tmp_path/'runs')
    before=deepcopy(project.to_dict())
    job=jobs.start(project)
    assert entered.wait(2)
    project.name='edited while running'
    project.add_fact('codeActivationPrivilege(ttc_rf_frontend_module,user).')
    assert read_json(jobs.folder(job['id'])/'project.json')==before
    assert 'codeActivationPrivilege' not in (jobs.folder(job['id'])/'static.P').read_text()
    with pytest.raises(AnalysisBusy): jobs.start(project)
    assert jobs.cancel(job['id'])['state']=='cancelling'
    assert finished.wait(2)
    assert jobs.cancel(job['id'])['state']=='cancelled'
    assert jobs.history()[0]['id']==job['id']
    with pytest.raises(ValueError): jobs.result(job['id'])


def test_runtime_failures_are_not_empty_success_results(project,tmp_path,monkeypatch):
    def unavailable(*args,**kwargs): return 1
    monkeypatch.setattr(JobManager,'command',unavailable)
    jobs=JobManager(tmp_path/'runs')
    job=jobs.start(project)
    deadline=time.monotonic()+5
    while jobs.status(job['id'])['state'] in {'queued','running'}:
        assert time.monotonic()<deadline
        time.sleep(.01)
    assert jobs.status(job['id'])['state']=='failed'
    assert 'Docker' in jobs.status(job['id'])['message']
    assert not (jobs.folder(job['id'])/'results.json').exists()


def test_recovery_only_on_explicit_server_start_and_artifacts_are_allowlisted(tmp_path):
    folder=tmp_path/'runs'/('a'*32);folder.mkdir(parents=True)
    write_json(folder/'status.json',{'id':'a'*32,'state':'running','created_at':'2026-11-05'})
    jobs=JobManager(tmp_path/'runs')
    assert jobs.status('a'*32)['state']=='running'
    jobs.recover()
    assert jobs.status('a'*32)['state']=='interrupted'
    (folder/'static.P').write_text('attacker(a).')
    (folder/'unrelated.txt').write_text('not part of the analysis')
    with zipfile.ZipFile(jobs.download('a'*32)) as archive:
        assert 'static.P' in archive.namelist()
        assert 'unrelated.txt' not in archive.namelist()
    with pytest.raises(KeyError): jobs.folder('../outside')


def test_threat_attribution_uses_actual_deriving_rule_and_preserves_prerequisites(project,tmp_path):
    target=tmp_path/'goal_1';target.mkdir()
    with (target/'VERTICES.CSV').open('w',newline='') as stream:
        csv.writer(stream).writerows([
            [1,'replayCmd(red_team,ttc_rf_frontend_module)','OR',0],
            [2,'RULE 1 (EX 0001 01 Replay recorded commands)','AND',0],
            [3,'canUseRFTransmitter(red_team,radio)','OR',0],
            [4,'RULE 2 (Helper transmitter availability)','AND',0],
            [5,'hasRFTransmitter(radio)','LEAF',1],
        ])
    with (target/'ARCS.CSV').open('w',newline='') as stream:
        csv.writer(stream).writerows([[0,1],[1,2],[2,3],[3,4],[4,5]])
    write_json(target/'paths.json',{'paths':[{'path_id':'path_test','rank':1,'risk':.2,'P_path':.1,
        'consequence':2,'proof_node_ids':[1,2,3,4,5],'proof_node_count':5,'proof_edge_count':4}]})
    result=build_results(tmp_path,project,[{'id':'g1','goal':'replayCmd(red_team,ttc_rf_frontend_module)','reachable':True}])
    assert len(result['threats'])==1
    threat=result['threats'][0]
    assert threat['technique']=='EX-0001.01'
    assert threat['assets']==['ttc_rf_frontend_module']
    assert threat['rules'][0]['prerequisites']==['canUseRFTransmitter(red_team,radio)']
    assert threat['path_ids']==['g1_path_test']
    assert result['graph']=={'nodes':5,'edges':4}


def test_unknown_run_is_404(tmp_path):
    client=TestClient(create_app(tmp_path/'saved'))
    assert client.get('/api/analyses/'+'0'*32).status_code==404
