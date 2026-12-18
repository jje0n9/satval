"""Opt-in full graph and RF model regression: python -m tests.verify_rf_pointing."""
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from shutil import copyfile
import subprocess
import sys

from satval_project import import_project
from satval_project.prolog import parse_document
from satval_project.verify import run_pipeline, compare_graph_results
from satval_web.templates import space_example
from tests.verify_orbit_migration import CASES

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def score_archived_graph(before, destination):
    """Compare the same scoring model on both sides of an orbit regression."""
    destination.mkdir()
    for name in ('VERTICES.CSV', 'ARCS.CSV'):
        copyfile(before/name, destination/name)
    subprocess.run([
        sys.executable, '-X', 'utf8', '-m', 'risk_assessment', '--mode', 'risk-report',
        '--vertices', str(destination/'VERTICES.CSV'), '--arcs', str(destination/'ARCS.CSV'),
        '--time', str(before/'input_time_analysis.json'),
        '--env', read(before/'paths.json')['env'],
        '--out', str(destination/'risk_report.html'), '--paths-out', str(destination/'paths.json'),
    ], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    return destination


def main():
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    output = ROOT/'examples/output/rf_pointing'/stamp
    output.mkdir(parents=True, exist_ok=False)
    baseline = ROOT/'examples/output/orekit_migration/orekit'
    checks = []
    for name in CASES:
        inputs = baseline/name/'inputs'
        run = output/name/'run'
        run_pipeline(inputs/'scenario.yaml', inputs/'static.P', run, full=True)
        before = baseline/name/'run'
        def facts(p):
            return Counter(s.fact.render() for s in parse_document((p/'input.P').read_text(encoding='utf-8')) if s.fact)
        assert facts(run) == facts(before), name
        original = read(before/'input_time_analysis.json')
        current = read(run/'input_time_analysis.json')
        assert current.pop('rf_pointing')['enabled'] is False
        assert current == original, name
        reference = score_archived_graph(before, run.parent/'rescored_reference')
        graph = compare_graph_results(reference, run)
        row = dict(case=name, legacy_facts_equal=True, legacy_time_evidence_equal=True, **graph)
        checks.append(row)
        print(json.dumps(row), flush=True)

    # Hypothetical profile, not claimed as measured behavior of the TLE's satellite.
    project = space_example()
    entities = project.scenario['entities']
    sat = entities['satellite'][0] if isinstance(entities['satellite'], list) else entities['satellite']
    sat['rf']['antenna'] = dict(mode='target', target_id='mission_gs', beamwidth_deg=30, max_loss_db=30)
    entities['ground_station']['rf']['antenna'] = dict(mode='target', target_id='sat_main', beamwidth_deg=30, max_loss_db=30)
    entities['attacker']['rf']['antenna'] = dict(mode='target', target_id='sat_main', beamwidth_deg=30, max_loss_db=30)
    paths = project.export_inputs(output/'pointed/inputs')
    run_pipeline(paths['scenario'], paths['static'], output/'pointed/run', full=True)
    restored = import_project(paths['static'], paths['scenario'])
    assert project.scenario == restored.scenario and project.static_text() == restored.static_text()
    restored_paths = restored.export_inputs(output/'roundtrip/inputs')
    run_pipeline(restored_paths['scenario'], restored_paths['static'], output/'roundtrip/run', full=True)
    equality = compare_graph_results(output/'pointed/run', output/'roundtrip/run')
    report = read(output/'pointed/run/input_time_analysis.json')['rf_pointing']
    assert report == read(output/'roundtrip/run/input_time_analysis.json')['rf_pointing']
    assert report['enabled']
    assert any(l['blocked_by_pointing_samples'] > 0 for l in report['links'])
    assert any(l['passed_samples'] > 0 for l in report['links'])
    row = dict(case='pointed_space_example', scenario_roundtrip_equal=True,
               analysis_roundtrip=equality, rf_pointing=report)
    checks.append(row)
    print(json.dumps(row, ensure_ascii=False), flush=True)
    summary = dict(passed=True, scope='RF pointing; modes/eclipse deferred; ISL model unchanged',
                   output=str(output.relative_to(ROOT)), checks=checks,
                   sources={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
                            for p in sorted((ROOT/'satval_input_generator').glob('*.py'))})
    for path in [output/'verification.json', ROOT/'docs/rf-pointing-validation.json']:
        path.write_text(json.dumps(summary, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')


if __name__ == '__main__':
    main()
