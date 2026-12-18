"""Capture immutable pre/post migration runs and compare semantic artifacts."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import subprocess
import sys

from satval_project import import_project
from satval_project.prolog import parse_document
from satval_project.verify import compare_graph_results, run_pipeline
from satval_web.templates import space_example

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / 'examples/output/orekit_migration'
CASES = ('e01_rf_replay_from_scratch', 'e02_component_cross_sat_linked', 'space_dfd')


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def save(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def capture(label):
    directory = DEST / label
    directory.mkdir(parents=True, exist_ok=False)
    versions = {}
    for package in ('skyfield', 'orekit-jpype', 'JPype1', 'jdk4py', 'numpy'):
        try:
            versions[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            pass
    sources = {}
    for path in [ROOT/'SatVAL_rules.P', *(ROOT/'satval_input_generator').glob('*.py')]:
        sources[str(path.relative_to(ROOT))] = hashlib.sha256(path.read_bytes()).hexdigest()
        copied = directory/'source'/path.relative_to(ROOT)
        copied.parent.mkdir(parents=True, exist_ok=True)
        copied.write_bytes(path.read_bytes())
    save(directory/'manifest.json', dict(packages=versions, sources=sources))
    for name in CASES:
        if label == 'baseline':
            source = ROOT/'examples'/name
            project = space_example() if name == 'space_dfd' else import_project(source/'static.P', source/'scenario.yaml')
            paths = project.export_inputs(directory/name/'inputs', overwrite=False)
        else:
            # Reuse exact baseline inputs; do not rebuild a potentially changed example.
            source = DEST/'baseline'/name/'inputs'
            target = directory/name/'inputs'
            target.mkdir(parents=True)
            for file in source.iterdir():
                if file.is_file():
                    (target/file.name).write_bytes(file.read_bytes())
            paths = dict(static=target/'static.P', scenario=target/'scenario.yaml')
        run_pipeline(paths['scenario'], paths['static'], directory/name/'run', full=True)
        print(f'{label}: {name} complete', flush=True)


def compare():
    results = []
    for name in CASES:
        before, after = (DEST/label/name/'run' for label in ('baseline', 'orekit'))
        def facts(path):
            return Counter(s.fact.render() for s in parse_document((path/'input.P').read_text(encoding='utf-8')) if s.fact)
        if facts(before) != facts(after):
            raise AssertionError(f'{name}: generated facts differ')
        a, b = read(before/'input_time_analysis.json'), read(after/'input_time_analysis.json')
        for report in (a, b):
            report.pop('orbit_engine', None)
        if a != b:
            raise AssertionError(f'{name}: contact/time evidence differs')
        graph = compare_graph_results(before, after)
        results.append(dict(case=name, facts_equal=True, time_evidence_equal=True, **graph))
    result = dict(passed=True, cases=results)
    save(DEST/'comparison.json', result)
    print(json.dumps(result, indent=2))


def contact_modes():
    """Cover scalar spatial indexing and vector/goal-directed geometry paths."""
    source = DEST/'baseline/e02_component_cross_sat_linked/inputs'
    directory = DEST/'contact_modes'
    directory.mkdir(exist_ok=False)
    statements = parse_document((source/'static.P').read_text(encoding='utf-8'))
    geometry = ''.join(s.render() for s in statements if not (s.fact and s.fact.predicate=='attackGoal'))
    (directory/'geometry.P').write_text(geometry+'\nattackGoal(orbitalContact(red_team, sat_target)).\n',encoding='utf-8')
    cases = [
        ('spatial_full',source/'static.P',['--contact-index','spatial_grid']),
        ('goal_directed',source/'static.P',['--contact-inference','goal_directed','--contact-hop-bound','3','--contact-target','sat_target']),
        ('geometry_goal',directory/'geometry.P',['--contact-inference','goal_directed','--contact-hop-bound','3','--contact-target','sat_target']),
    ]
    rows=[]
    for name,static,options in cases:
        artifacts=[]
        for label in ('baseline','orekit'):
            target=directory/name/label
            target.mkdir(parents=True)
            bootstrap='import runpy; runpy.run_module("satval_input_generator",run_name="__main__")'
            if label=='baseline':
                bootstrap='import sys; sys.path.insert(0,sys.argv.pop(1)); '+bootstrap
            cmd=[sys.executable,'-X','utf8','-c',bootstrap]
            if label=='baseline':
                cmd.append(str(DEST/'baseline/source'))
            cmd += ['--scenario',str(source/'scenario.yaml'),'--static',str(static),'--rules',str(ROOT/'SatVAL_rules.P'),
                    '--out',str(target/'input.P'),*options]
            with (target/'run.log').open('w',encoding='utf-8') as log:
                subprocess.run(cmd,cwd=ROOT,env={**os.environ,'PYTHONUTF8':'1'},stdout=log,stderr=subprocess.STDOUT,check=True)
            facts=Counter(s.fact.render() for s in parse_document((target/'input.P').read_text(encoding='utf-8')) if s.fact)
            report=read(target/'input_time_analysis.json')
            report.pop('orbit_engine',None)
            artifacts.append((facts,report))
        assert artifacts[0]==artifacts[1], name
        rows.append(dict(case=name, facts_equal=True,time_evidence_equal=True))
    save(directory/'comparison.json',dict(passed=True,cases=rows))
    print(json.dumps(rows,indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture', choices=['baseline', 'orekit'])
    parser.add_argument('--compare', action='store_true')
    parser.add_argument('--contact-modes', action='store_true')
    args = parser.parse_args()
    if args.capture:
        capture(args.capture)
    if args.compare:
        compare()
    if args.contact_modes:
        contact_modes()
