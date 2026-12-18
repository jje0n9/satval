"""Opt-in Docker/MulVAL integration verification: python -m tests.verify_space_example.

Uses isolated workspace_data runs. No saved editor projects are changed.
"""
from copy import deepcopy
from pathlib import Path
import json
import time

from satval_project import Project, import_project
from satval_web.analysis import ACTIVE, JobManager, fingerprint
from satval_web.editor import edit
from satval_web.templates import space_example

ROOT = Path(__file__).resolve().parents[1]


def main():
    directory = ROOT / 'workspace_data/space_example_verification'
    jobs = JobManager(directory / 'runs')
    source = space_example()
    paths = source.export_inputs(directory / 'export', overwrite=True)
    restored = import_project(paths['static'], paths['scenario'])
    assert source.static_text() == restored.static_text()
    assert source.scenario == restored.scenario
    assert source.diagram == restored.diagram
    assert source.extensions == restored.extensions
    assert fingerprint(source) == fingerprint(restored)

    def run(name, project):
        job = jobs.start(project)
        deadline = time.monotonic() + 180
        while jobs.status(job['id'])['state'] in ACTIVE or jobs.active:
            if time.monotonic() > deadline:
                jobs.cancel(job['id'])
                raise TimeoutError(name)
            time.sleep(.15)
        assert jobs.status(job['id'])['state'] == 'completed', jobs.status(job['id'])
        result = jobs.result(job['id'])
        record = dict(name=name, id=job['id'], reachable=result['goals'][0]['reachable'],
                      threats=len(result['threats']), paths=len(result['paths']),
                      techniques=sorted({t['technique'] for t in result['threats']}))
        print(json.dumps(record), flush=True)
        return record, result

    base, result = run('space_example', source)
    assert base['reachable'] and base['threats'] > 0 and base['paths'] > 0
    after, reimported = run('static_scenario_roundtrip', restored)
    def signature(value):
        return (sorted((t['technique'], t['conclusion']) for t in value['threats']),
                sorted((p['risk'], p['probability'], p['consequence'], p['proof_nodes'], p['proof_edges']) for p in value['paths']))
    assert signature(result) == signature(reimported)
    checks = [base, after]
    # Vulnerability, directed bus and permission are necessary to this goal.
    # Origin validation weakness is only necessary to the spoofing branch;
    # a compromised source can still misuse its explicitly permitted operation.
    for name, remove in [
        ('without_rf_parser_vulnerability', 'vulExists(ttc, example_tc_parser_rce, ttc_tc_main, remoteExploit, execCode)'),
        ('without_tt_c_obc_bus', 'internalBusConnection(ttc, obc, can)'),
        ('without_bus_origin_weakness', 'busOriginValidationWeak(obc)'),
        ('without_interface_permission', 'interfacePermission(ttc, obc, modify_values)'),
    ]:
        candidate = Project.from_dict(deepcopy(source.to_dict()))
        for statement in list(candidate.facts):
            if statement.fact.render() == remove:
                candidate.remove_fact(statement.id)
        record, reduced = run(name, candidate)
        if name == 'without_bus_origin_weakness':
            assert record['reachable'] and 0 < record['paths'] < base['paths']
            assert 'EX-0014.02' not in record['techniques']
            assert not any('spoofInternal(' in t['conclusion'] for t in reduced['threats'])
        else:
            assert not record['reachable'] and record['paths'] == 0, record
        checks.append(record)
    # Replacing the essential bus with a generic drawing must not silently keep
    # bus reachability, but must still run and return an honest unreachable goal.
    flow = next(f for f in source.graph()['flows'] if f['source'] == 'ttc' and f['target'] == 'obc')
    generic = edit(source, dict(type='update_flow', id=flow['id'], source='ttc', target='obc', kind='data_flow', label='수신 명령'))
    record, generic_result = run('tt_c_obc_as_generic_data_flow', generic)
    assert not record['reachable'] and record['paths'] == 0
    assert generic_result['connection_coverage']['logical_count'] == 3
    checks.append(record)
    verification = dict(passed=True, rules_sha256=jobs.status(base['id'])['rules_sha256'],
                        roundtrip_equal=True, checks=checks,
                        threats=[dict(technique=t['technique'], conclusion=t['conclusion']) for t in result['threats']])
    (ROOT/'docs/space-example-verification.json').write_text(json.dumps(verification, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    main()
