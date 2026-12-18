from copy import deepcopy
import io
import json
from pathlib import Path
import zipfile

from fastapi.testclient import TestClient
import pytest
import yaml

from satval_project import Project, load_project
from satval_project.exchange import conversion_report, export_static, extract_metadata
from satval_web.app import create_app, import_files, view
from satval_web.editor import edit
from satval_web.templates import space_example

ROOT = Path(__file__).resolve().parents[1]


def pairs(p):
    return {(r['source'], r['target']) for r in p.graph()['relationships']}


def model():
    p = Project('운용 관계')
    for fact in ('groundStation(gs_a).', 'groundStation(gs_b).', 'satellite(sat_a).', 'satellite(sat_b).'):
        p.add_fact(fact)
    return p


def set_links(p, asset, selected):
    return edit(p, {'type': 'mission_links', 'id': asset, 'related_ids': selected})


def test_many_to_many_relationship_edits_from_either_region_keep_other_facts():
    p = model()
    p.add_fact('compLink( gs_a, sat_a ).')
    p.add_fact('hasAuditLog(sat_a).')
    original = p.static_text()
    p = set_links(p, 'gs_a', ['sat_a', 'sat_a'])
    assert p.static_text() == original  # No-op preserves formatting, order and fact identity.
    p = set_links(p, 'gs_a', ['sat_a', 'sat_b', 'sat_b'])
    assert p.static_text().startswith(original)
    assert pairs(p) == {('gs_a', 'sat_a'), ('gs_a', 'sat_b')}
    assert not p.graph()['flows']
    p = set_links(p, 'sat_a', ['gs_a', 'gs_b'])
    assert pairs(p) == {('gs_a', 'sat_a'), ('gs_a', 'sat_b'), ('gs_b', 'sat_a')}
    p = set_links(p, 'sat_a', ['gs_b'])
    assert pairs(p) == {('gs_a', 'sat_b'), ('gs_b', 'sat_a')}
    assert 'hasAuditLog(sat_a).' in p.static_text()
    p = set_links(p, 'gs_b', [])
    assert pairs(p) == {('gs_a', 'sat_b')}
    p = edit(p, {'type': 'delete_node', 'id': 'sat_b'})
    assert not pairs(p)


@pytest.mark.parametrize('asset,selected', [
    ('gs_a', ['gs_b']), ('sat_a', ['sat_b']), ('gs_a', ['absent']),
    ('absent', []), ('gs_a', None), ('gs_a', 'sat_a'), ('gs_a', [1]),
])
def test_invalid_relationship_edit_is_atomic(asset, selected):
    p = model()
    before = p.to_dict()
    with pytest.raises(ValueError):
        set_links(p, asset, selected)
    assert p.to_dict() == before


def test_components_and_generic_trust_boundaries_cannot_own_mission_relations():
    p = edit(model(), {'type': 'add_node', 'kind': 'process', 'id': 'worker'})
    p = edit(p, {'type': 'boundary', 'id': 'trust_domain', 'label': '일반 신뢰 경계'})
    for asset in ('worker', 'trust_domain'):
        before = p.to_dict()
        with pytest.raises(ValueError):
            set_links(p, asset, ['sat_a'])
        assert p.to_dict() == before


def test_legacy_relationship_is_projected_as_property_without_mutating_metadata_or_data_flows():
    p = space_example()
    sid = p.add_fact('compLink(mission_gs, sat_main).')
    p.diagram.setdefault('flow_metadata', {})[sid] = {
        'label': '기존 운용 관계', 'source_handle': 'right', 'route_offset': {'x': 20, 'y': 40}}
    before = deepcopy(p.to_dict())
    result = view(p)
    assert p.to_dict() == before
    assert not any(f['kind'] == 'ground_link' for f in result['graph']['flows'])
    assert result['graph']['relationships'] == [{'id': sid, 'kind': 'ground_link', 'source': 'mission_gs', 'target': 'sat_main'}]
    assert result['conversion']['relationships'][0]['fact'] == 'compLink(mission_gs, sat_main).'
    assert result['conversion']['logical_count'] == 2
    changed = set_links(p, 'mission_gs', [])
    assert changed.diagram['flows'] == before['diagram']['flows']
    assert changed.scenario == before['scenario']
    assert conversion_report(changed)['logical_count'] == 2


def test_unknown_imported_relationship_is_retained_until_explicitly_removed():
    p = model()
    p.add_fact('compLink(gs_a, undeclared_satellite).')
    p = set_links(p, 'gs_a', ['undeclared_satellite', 'sat_a'])
    assert pairs(p) == {('gs_a', 'undeclared_satellite'), ('gs_a', 'sat_a')}
    assert pairs(set_links(p, 'gs_a', ['sat_a'])) == {('gs_a', 'sat_a')}


def test_relationship_is_no_longer_editable_as_data_flow():
    p = model()
    before = p.to_dict()
    with pytest.raises(ValueError, match='asset-area properties'):
        edit(p, {'type': 'add_flow', 'source': 'gs_a', 'target': 'sat_a', 'kind': 'ground_link'})
    assert p.to_dict() == before


def test_export_zip_and_plain_static_import_preserve_operational_relationship(tmp_path):
    p = load_project(ROOT / 'tests/fixtures/legacy/projects/e01.satval.json')
    p = set_links(p, 'mission_gs', ['sat_main'])
    p = edit(p, {'type': 'update_node', 'id': 'mission_gs', 'label': '임무 지상국'})
    client = TestClient(create_app(tmp_path / 'saved'))
    result = client.post('/api/project/export', json={'project': p.to_dict()})
    assert result.status_code == 200
    with zipfile.ZipFile(io.BytesIO(result.content)) as archive:
        files = [{'name': name, 'text': archive.read(name).decode()} for name in ('static.P', 'scenario.yaml')]
        report = json.loads(archive.read('conversion-report.json'))
        assert report['relationships'][0]['fact'] == 'compLink(mission_gs, sat_main).'
    raw, _ = extract_metadata(files[0]['text'])
    assert raw == p.static_text()
    assert yaml.safe_load(files[1]['text']) == p.scenario
    response = client.post('/api/project/import', json={'files': files})
    assert response.status_code == 200
    restored = Project.from_dict(response.json()['project'])
    assert restored.static_text() == p.static_text()
    assert restored.scenario == p.scenario
    assert restored.diagram == p.diagram
    assert restored.graph() == p.graph()
    files[0]['text'] = raw  # Relationship is an executable fact; no DFD comment is required.
    plain = import_files(files)
    assert pairs(plain) == {('mission_gs', 'sat_main')}
    assert plain.static_text() == p.static_text()
    assert not any(f['kind'] == 'ground_link' for f in plain.graph()['flows'])


def test_static_edits_override_relationships_even_with_old_diagram_metadata():
    p = set_links(model(), 'gs_a', ['sat_a'])
    source = export_static(p)
    updated = edit(p, {'type': 'static_source', 'text': source.replace('compLink(gs_a, sat_a).', 'compLink(gs_a, sat_b).')})
    assert pairs(updated) == {('gs_a', 'sat_b')}
    removed = edit(p, {'type': 'static_source', 'text': source.replace('compLink(gs_a, sat_a).', '')})
    assert not pairs(removed)
