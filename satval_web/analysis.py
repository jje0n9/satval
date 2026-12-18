"""Local, snapshot-based jobs using the existing generator, MulVAL and NRS engine."""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from threading import Event, Lock, Thread
import time
from uuid import uuid4
import zipfile

import yaml

from satval_project import Project
from satval_project.exchange import conversion_report
from satval_project.prolog import ATOM, NUMBER, VARIABLE, parse_document, parse_term
from satval_rules.inspect import parse as parse_rules
from risk_assessment.io import load_arcs, load_vertices
from risk_assessment.labels import _sparta_id_from_rule_label
from satval_input_generator.orekit_runtime import runtime_identity

ROOT = Path(__file__).resolve().parents[1]
ACTIVE = {'queued', 'running', 'cancelling'}
IMAGE = 'wilbercui/mulval'
PHASES = {'prepare': '실행 준비', 'preprocess': 'RF·ISL 및 분석 입력 계산',
          'mulval': '위협·공격 그래프 추론', 'risk': '공격 경로·위험도 계산', 'results': '결과 정리'}


def now():
    return datetime.now(timezone.utc).isoformat()


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write_json(path, value):
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')
    temporary.replace(path)


def static_input(project):
    # Execute parsed facts, never opaque directives or raw Prolog from uploads.
    return '\n'.join(s.fact.render()+'.' for s in project.statements if s.fact)+'\n'


@lru_cache(maxsize=1)
def engine_key():
    files = [ROOT/'SatVAL_rules.P', *Path(__file__).parent.glob('*.py'),
             *(ROOT/'satval_input_generator').glob('*.py'), *(ROOT/'satval_project').glob('*.py'), *(ROOT/'risk_assessment').glob('*.py'),
             *(ROOT/'risk_assessment/data').glob('*.csv')]
    return hashlib.sha256(b''.join(p.read_bytes() for p in sorted(files))).hexdigest()


def fingerprint(project):
    def canonical(value):
        if isinstance(value, dict): return {k: canonical(v) for k,v in value.items()}
        if isinstance(value, list): return [canonical(v) for v in value]
        if isinstance(value, float) and value.is_integer(): return int(value)
        return value
    coverage = conversion_report(project)
    value = {'facts': sorted({s.fact.render() for s in project.statements if s.fact}),
             'flows': sorted((f['source'], f['target'], f['label'], f['status']) for f in coverage['flows']),
             'opaque': [s.source for s in project.statements if s.opaque],
             'scenario': canonical(project.scenario), 'engine': engine_key(), 'orbit_runtime': runtime_identity()}
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


class AnalysisInputError(ValueError):
    def __init__(self, issues):
        super().__init__(issues[0]['message'])
        self.issues = issues


class AnalysisBusy(ValueError):
    pass


def check_input(project, rules_text):
    issues = [i.to_dict() for i in project.validate() if i.severity=='error']
    parsed, _ = parse_rules(rules_text)
    primitive = {f'{p.name}/{p.arity}' for p in parsed.primitives}
    derived = {f'{p.name}/{p.arity}' for p in parsed.derived}
    def add(code, message, location='analysis'):
        issues.append(dict(severity='error', code=code, message=message, location=location))
    if not project.goals:
        add('missing_goal', '공격 목표를 지정한 뒤 분석을 실행하세요. DFD에서 Target 요소의 공격 목표를 설정할 수 있습니다.')
    def ground(value):
        if VARIABLE.fullmatch(value): return False
        term = parse_term(value)
        return all(ground(a) for a in term.arguments) if term else bool(ATOM.fullmatch(value) or NUMBER.fullmatch(value) or value.startswith(("'", '"')))
    for s in project.statements:
        if s.opaque:
            add('executable_source', '웹 분석은 입력 사실만 실행합니다. 사용자 정의 규칙·지시문을 제거하고 검토된 규칙을 사용하세요.', s.id)
        if not s.fact: continue
        fact = s.fact
        if not all(ground(a) for a in fact.arguments):
            add('non_ground_input', '웹 분석에는 변수가 없는 구체적인 입력 사실과 공격 목표가 필요합니다.', s.id)
        if fact.predicate=='attackGoal':
            inner = parse_term(fact.arguments[0]) if len(fact.arguments)==1 else None
            if inner is None or inner.signature not in derived:
                add('unknown_goal', '검토된 규칙이 도출하는 술어로 공격 목표를 지정하세요.', s.id)
        elif fact.signature not in primitive:
            add('unsupported_input', f'{fact.signature}는 분석용 원시 입력이 아닙니다. 초기 실행 권한은 initialExecution으로 지정하고 도출 상태는 규칙이 계산하도록 하세요.', s.id)
    if issues: raise AnalysisInputError(issues)


def options_for(value):
    value = value or {}
    if not isinstance(value, dict): raise ValueError('분석 옵션이 올바르지 않습니다.')
    env = value.get('environment', 'med')
    limit = value.get('max_paths', 5000)
    if env not in {'low', 'med', 'high'}: raise ValueError('위험도 환경은 low, med, high 중 하나여야 합니다.')
    if type(limit) is not int or not 1 <= limit <= 5000: raise ValueError('경로 탐색 상한은 1~5000 사이의 정수여야 합니다.')
    return {'environment': env, 'max_paths': limit, 'max_depth': 1000}


class Stopped(Exception):
    pass


class JobManager:
    def __init__(self, directory):
        self.directory = Path(directory).resolve()
        self.lock = Lock()
        self.active = None
        self.events = {}
    def recover(self):
        # Called on server startup, not when importing the app in other processes.
        for path in self.directory.glob('*/status.json'):
            try:
                status = read_json(path)
                if status['state'] in ACTIVE:
                    status.update(state='interrupted', message='서버가 다시 시작되어 분석이 중단됐습니다. 다시 실행하세요.', finished_at=now())
                    write_json(path, status)
            except (OSError, ValueError, KeyError):
                continue

    def folder(self, job_id):
        if not re.fullmatch('[0-9a-f]{32}', job_id): raise KeyError('분석 ID가 올바르지 않습니다.')
        folder = self.directory/job_id
        if not (folder/'status.json').exists(): raise KeyError('분석 기록을 찾을 수 없습니다.')
        return folder

    def status(self, job_id):
        with self.lock: return read_json(self.folder(job_id)/'status.json')

    def history(self):
        with self.lock:
            rows = []
            for path in self.directory.glob('*/status.json'):
                try: rows.append(read_json(path))
                except (OSError, ValueError): continue
            return sorted(rows, key=lambda r:r['created_at'], reverse=True)[:30]

    def update(self, job_id, **changes):
        with self.lock:
            path = self.folder(job_id)/'status.json'
            status = read_json(path)
            status.update(changes)
            write_json(path, status)

    def start(self, project, options=None):
        project = Project.from_dict(project.to_dict())
        rules = (ROOT/'SatVAL_rules.P').read_text(encoding='utf-8')
        check_input(project, rules)
        options = options_for(options)
        with self.lock:
            if self.active: raise AnalysisBusy('다른 분석이 실행 중입니다. 완료를 기다리거나 실행 중인 분석을 중지하세요.')
            job_id = uuid4().hex
            folder = self.directory/job_id
            folder.mkdir(parents=True)
            goals = list(dict.fromkeys(g.arguments[0] for g in project.goals))
            status = dict(id=job_id, project_name=project.name, state='queued', phase='prepare',
                message='분석 실행을 준비하고 있습니다.', created_at=now(), started_at=None, finished_at=None,
                input_key=fingerprint(project), rules_sha256=hashlib.sha256(rules.encode()).hexdigest(),
                orbit_runtime=runtime_identity(),
                options=options, goal_count=len(goals), goal_index=0)
            write_json(folder/'project.json', project.to_dict())
            write_json(folder/'status.json', status)
            (folder/'static.P').write_text(static_input(project), encoding='utf-8')
            (folder/'rules.P').write_text(rules, encoding='utf-8')
            (folder/'scenario.yaml').write_text(yaml.safe_dump(project.scenario, allow_unicode=True, sort_keys=False), encoding='utf-8')
            event = Event()
            self.events[job_id] = event
            self.active = job_id
            Thread(target=self.execute, args=(job_id, project, goals, options, event), daemon=True, name='satval-analysis').start()
            return status

    def cancel(self, job_id):
        with self.lock:
            path = self.folder(job_id)/'status.json'
            status = read_json(path)
            event = self.events.get(job_id)
            if status['state'] in ACTIVE and event:
                event.set()
                status.update(state='cancelling', message='실행 중인 분석을 중지하고 있습니다.')
                write_json(path, status)
            return status

    def command(self, job_id, phase, args, event, timeout, cwd=ROOT):
        if event.is_set(): raise Stopped()
        self.update(job_id, phase=phase, message=PHASES[phase])
        folder = self.folder(job_id)
        with (folder/'run.log').open('a', encoding='utf-8') as log:
            log.write('\n['+phase+'] '+now()+'\n'); log.flush()
            try:
                process = subprocess.Popen(args, cwd=cwd, env={**os.environ, 'PYTHONUTF8':'1'},
                    stdout=log, stderr=subprocess.STDOUT)
            except FileNotFoundError as exc:
                raise RuntimeError('Docker 실행 파일을 찾을 수 없습니다. Docker Desktop을 설치·실행한 뒤 다시 시도하세요.') from exc
            start = time.monotonic()
            try:
                while process.poll() is None:
                    if event.wait(.15): raise Stopped()
                    if time.monotonic()-start > timeout:
                        raise TimeoutError(f'{PHASES[phase]} 시간이 초과되었습니다. 분석 기간이나 경로 탐색 상한을 줄여 다시 실행하세요.')
                if event.is_set(): raise Stopped()
                return process.returncode
            finally:
                if process.poll() is None:
                    process.terminate()
                    try: process.wait(timeout=5)
                    except subprocess.TimeoutExpired: process.kill(); process.wait(timeout=5)

    def execute(self, job_id, project, goals, options, event):
        folder = self.folder(job_id)
        container = 'satval-web-'+job_id
        stopped = False
        try:
            self.update(job_id, state='running', started_at=now())
            code = self.command(job_id, 'prepare', ['docker','image','inspect',IMAGE,'--format','{{.Id}}'], event, 20)
            if code: raise RuntimeError('Docker 엔진 또는 wilbercui/mulval 이미지를 사용할 수 없습니다. Docker Desktop 실행 상태와 로컬 이미지를 확인하세요.')
            code = self.command(job_id, 'preprocess', [sys.executable,'-m','satval_input_generator',
                '--static',str(folder/'static.P'),'--scenario',str(folder/'scenario.yaml'),
                '--rules',str(folder/'rules.P'),'--out',str(folder/'input.P')], event, 120)
            if code:
                lines = (folder/'run.log').read_text(encoding='utf-8', errors='replace').splitlines()
                detail = next((line for line in reversed(lines) if line.startswith(('ValueError:', 'RuntimeError:'))), '')
                raise RuntimeError('분석 입력 계산에 실패했습니다. TLE·시간·Orekit 데이터 설정과 실행 로그를 확인하세요. ' + detail)
            input_statements = parse_document((folder/'input.P').read_text(encoding='utf-8'))
            base = ''.join(s.render() for s in input_statements if not(s.fact and s.fact.predicate=='attackGoal'))
            goal_results = []
            for index, goal in enumerate(goals, 1):
                self.update(job_id, goal_index=index)
                target = folder/f'goal_{index}'
                target.mkdir()
                (target/'input.P').write_text(base+'\nattackGoal('+goal+').\n', encoding='utf-8')
                args = ['docker','run','--rm','--network','none','--name',container,
                    '--mount',f'type=bind,source={folder.resolve()},target=/work',
                    '-w',f'/work/goal_{index}',IMAGE,'bash','-lc',
                    f'timeout 300 graph_gen.sh /work/goal_{index}/input.P -l -r /work/rules.P']
                log_start = (folder/'run.log').stat().st_size
                code = self.command(job_id, 'mulval', args, event, 330)
                with (folder/'run.log').open('rb') as log:
                    log.seek(log_start); output = log.read().decode('utf-8', errors='replace')
                xsb = (target/'xsb_log.txt').read_text(encoding='utf-8', errors='replace') if (target/'xsb_log.txt').exists() else ''
                no_paths = (code==1 and re.search(r'^No attack paths found\.$', output, re.M) and (target/'trace_output.P').exists()
                            and bool(xsb) and not re.search(r'\+\+Error|Undefined predicate|Abort', xsb, re.I))
                if no_paths:
                    goal_results.append(dict(id=f'g{index}', goal=goal, reachable=False, path_count=0))
                    continue
                if code or not (target/'VERTICES.CSV').exists():
                    raise RuntimeError('위협 추론에 실패했습니다. 실행 로그에서 MulVAL 오류를 확인하세요.')
                if not load_vertices(str(target/'VERTICES.CSV')):
                    raise RuntimeError('분석 엔진이 유효한 공격 그래프를 반환하지 않았습니다.')
                def compact(term):
                    fact = parse_term(term)
                    if fact and fact.arguments: return fact.predicate+'('+','.join(compact(a) for a in fact.arguments)+')'
                    if term.startswith("'") and term.endswith("'") and ATOM.fullmatch(term[1:-1]): return term[1:-1]
                    return term.strip()
                actual_goal = next((n.label for n in load_vertices(str(target/'VERTICES.CSV')).values()
                                    if compact(n.label)==compact(goal)), None)
                if not actual_goal: raise RuntimeError('요청한 공격 목표와 엔진 결과가 일치하지 않습니다.')
                args = [sys.executable,'-m','risk_assessment','--mode','risk-report',
                    '--vertices',str(target/'VERTICES.CSV'),'--arcs',str(target/'ARCS.CSV'),
                    '--goal-regex','^'+re.escape(actual_goal)+'$',
                    '--time',str(folder/'input_time_analysis.json'),
                    '--preprocessing-metadata',str(folder/'input_preprocessing_metadata.json'),
                    '--env',options['environment'],'--max-paths',str(options['max_paths']),
                    '--max-depth',str(options['max_depth']),'--out',str(target/'risk_report.html'),
                    '--paths-out',str(target/'paths.json')]
                code = self.command(job_id, 'risk', args, event, 180)
                if code or not (target/'paths.json').exists():
                    raise RuntimeError('공격 경로·위험도 계산에 실패했습니다. 실행 로그를 확인하세요.')
                paths = read_json(target/'paths.json')
                goal_results.append(dict(id=f'g{index}', goal=goal, reachable=True,
                    path_count=len(paths['paths']), enumeration=paths['enumeration']))
            if event.is_set(): raise Stopped()
            self.update(job_id, phase='results', message=PHASES['results'])
            result = build_results(folder, project, goal_results)
            write_json(folder/'results.json', result)
            if event.is_set(): raise Stopped()
            self.update(job_id, state='completed', finished_at=now(), message='분석이 완료되었습니다.',
                threat_count=len(result['threats']), path_count=len(result['paths']))
        except Stopped:
            stopped = True
            self.update(job_id, state='cancelling', message='실행 중인 분석 프로세스를 정리하고 있습니다.')
        except Exception as exc:
            self.update(job_id, state='failed', finished_at=now(), message=str(exc))
            with (folder/'run.log').open('a', encoding='utf-8') as log: log.write('\nERROR: '+repr(exc)+'\n')
        finally:
            if event.is_set() or self.status(job_id)['state']=='failed':
                try: subprocess.run(['docker','rm','-f',container], capture_output=True, timeout=15)
                except (OSError, subprocess.TimeoutExpired): pass
            with self.lock:
                self.events.pop(job_id, None)
                if self.active==job_id: self.active=None
                if stopped:
                    status = read_json(folder/'status.json')
                    status.update(state='cancelled', finished_at=now(), message='분석을 중지했습니다. 결과는 완료된 분석에서 확인할 수 있습니다.')
                    write_json(folder/'status.json', status)

    def result(self, job_id):
        if self.status(job_id)['state']!='completed': raise ValueError('아직 완료된 분석 결과가 없습니다.')
        return read_json(self.folder(job_id)/'results.json')

    def path(self, job_id, path_id):
        result = self.result(job_id)
        record = next((p for p in result['paths'] if p['id']==path_id), None)
        if not record: raise KeyError('공격 경로를 찾을 수 없습니다.')
        source = read_json(self.folder(job_id)/('goal_'+record['goal_id'][1:])/'paths.json')
        path = next(p for p in source['paths'] if p['path_id']==record['source_id'])
        timing_path = self.folder(job_id)/'input_time_analysis.json'
        timing = read_json(timing_path) if timing_path.exists() else {}
        links = {parse_term(n['label']).render() for n in path.get('proof_nodes', [])
                 if n['label'].startswith('linkCapable(') and parse_term(n['label'])}
        path['link_evidence'] = [link for link in timing.get('links', [])
                                 if (term := parse_term(link.get('link', ''))) and term.render() in links]
        path['sample_step_seconds'] = timing.get('step_s')
        snapshot = self.folder(job_id)/'project.json'
        if snapshot.exists():
            from .path_dfd import project_path
            path['dfd'] = project_path(Project.from_dict(read_json(snapshot)), path, timing)
        return path

    def download(self, job_id):
        folder = self.folder(job_id)
        if self.status(job_id)['state'] in ACTIVE: raise ValueError('분석이 끝난 뒤 실행 기록을 다운로드하세요.')
        archive = folder/'analysis.zip'
        names = {'status.json','project.json','static.P','scenario.yaml','rules.P','input.P','results.json',
                 'run.log','input_time_analysis.json','input_rule_contracts.json','input_preprocessing_metadata.json',
                 'VERTICES.CSV','ARCS.CSV','paths.json','risk_report.html','xsb_log.txt'}
        with self.lock:
            if not archive.exists():
                with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as zipout:
                    for file in folder.rglob('*'):
                        if file.is_file() and file.name in names: zipout.write(file, file.relative_to(folder).as_posix())
        return archive


def build_results(folder, project, goals):
    assets = {n['id']: {'id':n['id'], 'label':n.get('label', n['id']), 'kind':n.get('kind')} for n in project.graph()['nodes']}
    threats, paths = {}, []
    graph_count = {'nodes':0, 'edges':0}
    for goal in goals:
        if not goal['reachable']: continue
        target = folder/('goal_'+goal['id'][1:])
        nodes = load_vertices(str(target/'VERTICES.CSV'))
        children, parents = load_arcs(str(target/'ARCS.CSV'))
        graph_count['nodes'] += len(nodes)
        graph_count['edges'] += sum(1 for p, cs in children.items() for c in set(cs) if p in nodes and c in nodes)
        rule_threats = defaultdict(list)
        for rid, node in nodes.items():
            if node.ntype!='AND': continue
            sid = _sparta_id_from_rule_label(node.label)
            if not sid: continue
            for conclusion in parents.get(rid, []):
                if conclusion not in nodes or nodes[conclusion].ntype=='AND': continue
                label = nodes[conclusion].label
                tid = hashlib.sha256((sid+'|'+label).encode()).hexdigest()[:16]
                fact = parse_term(label)
                related = [a for a in (fact.arguments if fact else []) if a in assets and assets[a]['kind']!='attacker']
                threat = threats.setdefault(tid, dict(id=tid, technique=sid, conclusion=label,
                    assets=list(dict.fromkeys(related)), goal_ids=[], rules=[], path_ids=[]))
                if goal['id'] not in threat['goal_ids']: threat['goal_ids'].append(goal['id'])
                rule = dict(goal_id=goal['id'], node_id=rid, label=node.label,
                    prerequisites=[nodes[c].label for c in children.get(rid, []) if c in nodes])
                threat['rules'].append(rule)
                rule_threats[rid].append(tid)
        source = read_json(target/'paths.json')
        for path in source['paths']:
            pid = goal['id']+'_'+path['path_id']
            tids = sorted({t for rid in path['proof_node_ids'] for t in rule_threats.get(rid, [])})
            for tid in tids: threats[tid]['path_ids'].append(pid)
            paths.append(dict(id=pid, source_id=path['path_id'], goal_id=goal['id'], goal=goal['goal'],
                rank=path['rank'], risk=path['risk'], probability=path['P_path'], consequence=path['consequence'],
                threat_ids=tids, proof_nodes=path['proof_node_count'], proof_edges=path['proof_edge_count']))
    paths.sort(key=lambda p:p['risk'], reverse=True)
    for rank, path in enumerate(paths,1): path['rank']=rank
    contracts_path = folder/'input_rule_contracts.json'
    return dict(goals=goals, threats=sorted(threats.values(), key=lambda t:(t['technique'], t['conclusion'])),
        orbit_engine=read_json(folder/'input_time_analysis.json').get('orbit_engine') if (folder/'input_time_analysis.json').exists() else None,
        rf_pointing=read_json(folder/'input_time_analysis.json').get('rf_pointing') if (folder/'input_time_analysis.json').exists() else None,
        paths=paths, assets=list(assets.values()), graph=graph_count,
        connection_coverage=conversion_report(project),
        warnings=[i.to_dict() for i in project.validate() if i.severity!='error'],
        input_contracts=read_json(contracts_path) if contracts_path.exists() else {},
        scope='선택한 공격 목표에 기여하는 위협과 AND/OR 증명 경로입니다. 모든 가능한 위협의 목록이나 실제 공격 발생 확률을 의미하지 않습니다.',
        enumeration_note='경로 개수 상한과 깊이 제한이 적용됩니다. 기법 조합이 같은 증명은 기존 엔진 기준으로 묶습니다. 미도달은 현재 입력에서 목표를 도출하지 못했다는 뜻입니다.')
