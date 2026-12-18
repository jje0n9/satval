"""Input boundary and provenance regressions for A01-A06."""
from pathlib import Path
import subprocess,sys
import pytest,yaml
from fastapi.testclient import TestClient
from satval_rules.contracts import validate_rf_directions
from satval_project import load_project
from satval_web.app import create_app

ROOT=Path(__file__).resolve().parents[1]

@pytest.mark.parametrize('direction',['isl','upink','_Direction'])
def test_rf_direction_contract_rejects_typos_and_isl(direction):
    with pytest.raises(ValueError,match='use islEndpoint'):
        validate_rf_directions(f'rfEndpoint(radio,{direction}).')

def test_valid_rf_and_isl_contracts_preserved():
    validate_rf_directions('rfEndpoint(tx,uplink). rfEndpoint(rx,downlink). islEndpoint(laser).')


def test_quoted_rf_direction_atoms_preserved():
    validate_rf_directions("rfEndpoint(tx,'uplink'). rfEndpoint(rx,'downlink').")

def test_cli_rejects_invalid_rf_even_without_explicit_rules(tmp_path):
    static=tmp_path/'bad.P';static.write_text('rfEndpoint(radio,isl).')
    result=subprocess.run([sys.executable,'-X','utf8','-m','satval_input_generator','--static',str(static),
        '--scenario',str(tmp_path/'not_loaded.yaml'),'--out',str(tmp_path/'input.P')],cwd=ROOT,capture_output=True,text=True,encoding='utf-8')
    assert result.returncode!=0 and 'use islEndpoint' in result.stderr
    assert not (tmp_path/'input.P').exists()

def test_dfd_import_reports_invalid_rf_and_export_is_blocked(tmp_path):
    project=load_project(ROOT/'tests/fixtures/legacy/projects/e02.satval.json')
    project.add_fact('rfEndpoint(relay_rf_frontend, isl).')
    client=TestClient(create_app(tmp_path/'projects'))
    response=client.post('/api/project/import',json={'files':[
        {'name':'static.P','text':project.static_text()},
        {'name':'scenario.yaml','text':yaml.safe_dump(project.scenario)}]})
    assert response.status_code==200,response.text
    body=response.json()
    assert any(i['code']=='rf_direction' and i['severity']=='error' for i in body['issues'])
    exported=client.post('/api/project/export',json={'project':body['project']})
    assert exported.status_code==422
    assert any(i['code']=='rf_direction' for i in exported.json()['issues'])
