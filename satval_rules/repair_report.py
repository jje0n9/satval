"""Publish evidence for A01-A06 repairs without overwriting the frozen audit."""
from __future__ import annotations

from collections import Counter
from pathlib import Path
import argparse
import gzip
import hashlib
import html
import json
import platform
import xml.etree.ElementTree as ET

from .audit_report import STYLE, findings
from .exhaustive import ROOT, write_json
from .witness import WitnessModel, variable


REPAIRS = {
    'A01': ('실제 인증·명령 권한 확인',
        'trustedUserControlPath는 도달 가능한 서비스의 authenticatedRole과 동일 역할의 send_commands 권한을 요구합니다. '
        '이미 execCode로 제어하는 노드는 해당 실행 역할의 send_commands 권한으로 별도 연결합니다.',
        '접근 불가 credential·viewer 역할은 차단하고, 허용된 로그인 세션과 실행 foothold는 유지합니다.'),
    'A02': ('재전송 파일의 읽기 권한 확인',
        'replayArtifact의 Path를 보존하여 동일 파일의 readableArtifact를 요구합니다.',
        '보호된 기록 파일이나 다른 파일의 읽기 권한으로는 재전송할 수 없습니다.'),
    'A03': ('코드 설치·활성화·trigger 분리',
        'activatedMaliciousCode는 코드·실행형 백도어·부트·하드웨어 경로 각각의 활성화 계약과 실제 실행 역할을 보존합니다. '
        'PNT·시간·절대시간·상대시간 실행은 이 상태와 해당 trigger를 함께 소비합니다. '
        '인증 우회용 backdoor는 실행형 implant로 취급하지 않습니다. 기존 R0163의 누락된 PNT trigger도 함께 보완했습니다.',
        '저장만 된 코드, 활성화 없는 백도어, 충족되지 않은 trigger는 차단하고 실제 코드·부트·하드웨어 활성화는 유지합니다.'),
    'A04': ('취약점·서비스 식별자 유지',
        'usableExploit(Att, Comp, Vuln, Service)로 식별자를 유지하고, 실제 uplink RF frame이 전달되는 '
        'spaceProtocolInfo의 Service를 networkServiceInfo와 vulExists의 Service에 일치시킵니다. '
        '이 분기의 도달성은 구체 RF 입력 경로로 확인합니다. obtainedExploit/2는 정보 요약으로 남깁니다.',
        '다른 취약점·서비스·RF handler를 섞으면 차단하고 일치하는 exploit과 수신 경로는 유지합니다.'),
    'A05': ('유출 데이터의 출처 유지',
        'groundExfilData와 partnerExfilData는 읽은 파일·출처·Data를, channelExfilData는 구성요소·채널·Data를 '
        '후속 theft까지 유지합니다. OOB도 실제 설정한 구성요소를 보존합니다. '
        'obtainedMissionData는 취득 요약으로 유지하지만 다른 유출 기법의 데이터 근거로 재사용하지 않습니다.',
        '다른 archive에서 읽은 데이터는 GS 경로로 귀속되지 않습니다. GS·하위 저장소·partner·OOB·payload·configured·developer의 일치 데이터는 유지합니다.'),
    'A06': ('RF·ISL 입력 계약 분리',
        'RF compLinkCapable을 uplink와 downlink 분기로 분리했습니다. CLI와 DFD import/export는 같은 '
        'rfEndpoint 방향 검증을 사용합니다. ISL은 islEndpoint를 사용하며 물리 계산은 scenario.yaml에 남습니다.',
        'rfEndpoint(..., isl)과 오타는 오류로 표시하고 내보내기를 차단합니다. 올바른 RF·ISL 경로와 인용된 RF 방향 atom은 유지합니다.'),
}


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def require_success(result):
    if any(result.get(k) for k in ('returncode', 'failures', 'missing', 'errors')):
        raise ValueError('Refuse to publish incomplete or failed XSB execution')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input-dir', type=Path, default=ROOT/'examples/output/rule_fixes')
    parser.add_argument('--out-dir', type=Path, default=ROOT/'docs/rule-fixes-2026-11-05')
    args = parser.parse_args()
    raw, out = args.input_dir, args.out_dir
    out.mkdir(parents=True, exist_ok=True)
    data = read(raw/'exhaustive/manifest.json')
    summary = read(raw/'exhaustive/summary.json')
    direct = read(raw/'direct/verification.json')
    follow = read(raw/'followups/verification.json')
    regression = read(raw/'regression/verification.json')
    roundtrip = read(raw/'roundtrip/verification.json')
    changes = read(out/'changes.json')
    text = (ROOT/'SatVAL_rules.P').read_text(encoding='utf-8')
    digest = hashlib.sha256(text.encode()).hexdigest()
    for record in (data, summary, direct, follow, regression, roundtrip):
        if record.get('rules_sha256') != digest:
            raise ValueError('Refuse stale verification evidence')
    assert changes['after_sha256'] == digest
    for result in (summary['execution'], follow['execution'], direct):
        require_success(result)
    assert regression['passed'] and regression['xsb']['passed'] and roundtrip['passed']
    suite = ET.parse(raw/'pytest.xml').getroot().find('testsuite')
    pytest = {k: int(suite.attrib[k]) for k in ('tests', 'failures', 'errors', 'skipped')}
    assert not any(pytest[k] for k in ('failures', 'errors', 'skipped'))

    # IDs in the historical findings refer to the frozen 489-clause program.
    removed = {c['old_rule'] for c in changes['changes'] if c['action'] == 'remove'}
    old_to_new = {old: new for new, old in enumerate(
        (i for i in range(1, changes['before_count']+1) if i not in removed), 1)}
    by_issue = {key: [] for key in REPAIRS}
    modified = {c['old_rule']: c for c in changes['changes'] if c['action'] == 'modify'}
    for old, c in modified.items():
        by_issue[c['issue']].append(old_to_new[old])
    start = len(old_to_new) + 1
    for new, c in enumerate(changes['added'], start):
        by_issue[c['issue']].append(new)
    repairs = []
    for original in findings():
        key = original['id']
        cases = [c for c in direct['cases'] if c.get('issue') == key]
        title, applied, acceptance = REPAIRS[key]
        repairs.append(dict(id=key, title=title, status='fixed_and_retested',
            original_cause=original['cause'], applied=applied, acceptance=acceptance,
            current_rules=by_issue[key], historical_rules=original['rules'],
            cases=cases, assertions=sum(len(c['yes'])+len(c['no']) for c in cases)))

    m = WitnessModel(text)
    byid = {c['id']: c for c in data['cases']}
    followmap = {c['original']: c for c in follow['cases'] if 'original' in c}
    resolutions = {e['edge']: e for e in follow['resolutions']}
    coverage = []
    for r in data['rules']:
        local = [byid[c] for c in r['local_cases']]
        full = [byid[c] for c in r['full_cases']]
        omissions = []
        for c in full:
            if c['kind'] != 'full_support_removal':
                continue
            explanation = followmap.get(c['id'])
            omissions.append(dict(premise=c['premise'], removed=c['removed'], results=c['results'],
                remaining_producers=[k for k, v in explanation['results'].items() if v] if explanation else []))
        coverage.append(dict(id=r['id'], source_line=r['line'], technique=r['technique'],
            head=r['head'], body=r['body'], description=r['description'],
            isolated_positive=local[0]['results']['hit'], isolated_removals=len(local)-1,
            isolated_removals_blocked=sum(not c['results']['hit'] for c in local[1:]),
            primitive_positive=full[0]['results'], witness=r['witness'], full_input_removals=omissions,
            repaired_issues=[key for key, ids in by_issue.items() if r['id'] in ids]))
    joins, probes = [], Counter()
    for e in data['edges']:
        row = {k: v for k, v in e.items() if k not in ('cases', 'witness')}
        row['resolution'] = resolutions[e['id']]['status'] if e['id'] in resolutions else 'primitive_supported_pair'
        row['probes'] = []
        for cid in e.get('cases', []):
            c = byid[cid]
            if c['kind'] == 'edge_argument_mismatch':
                h, b = m.rules[e['consumer']-1]
                arg = b[e['premise']].args[c['argument']]
                free = variable(arg) and sum(t.args.count(arg) for t in [h, *b]) == 1
                accepted = c['results']['consumer']
                probes[('unconstrained' if free else 'bound', accepted)] += 1
                row['probes'].append(dict(argument=c['argument'], unconstrained=free, accepted=accepted))
            else:
                row[c['kind']] = c['results']
        joins.append(row)
    assert not probes[('bound', True)]
    assert len(coverage) == changes['after_count']
    assert all(r['isolated_positive'] and r['isolated_removals']==r['isolated_removals_blocked'] for r in coverage)
    assert all(r['witness']['status']=='witness' for r in coverage)
    assert set(j['resolution'] for j in joins) <= {
        'primitive_supported_pair', 'constant_mismatch', 'nonsoftware_catalog_excludes_software_design'}
    summary.update(reported_findings_fixed=6, universal_semantic_proof=False,
        resolved_edges=dict(Counter(j['resolution'] for j in joins)), unresolved_searches=0,
        bound_argument_mismatches_rejected=probes[('bound', False)],
        unconstrained_arguments_accepted=probes[('unconstrained', True)],
        unexpected_bound_argument_acceptances=probes[('bound', True)],
        direct_execution={k: v for k, v in direct.items() if k!='cases'},
        followup_execution=follow['execution'], followup_cases=len(follow['cases']),
        regression={k: v for k, v in regression['xsb'].items() if k!='cases'},
        pytest=pytest, roundtrip=roundtrip, python=platform.python_version(),
        changed_clauses=dict(Counter(c['action'] for c in changes['changes']), added=len(changes['added'])))

    evidence = dict(manifest=data, followups=follow, direct=direct, regression=regression, roundtrip=roundtrip, pytest=pytest)
    compressed = gzip.compress(json.dumps(evidence, ensure_ascii=False, separators=(',', ':')).encode(), mtime=0)
    (out/'complete-evidence.json.gz').write_bytes(compressed)
    (out/'rules.snapshot.P').write_text(text, encoding='utf-8', newline='\n')
    for name, value in [('summary', summary), ('rule-coverage', coverage), ('join-coverage', joins),
                        ('repairs', repairs), ('old-to-new-rules', old_to_new)]:
        write_json(out/(name+'.json'), value)
    commands = [
        'python -m pytest -q --junitxml=examples/output/rule_fixes/pytest.xml',
        'python -m satval_rules.verify --xsb --examples --out-dir examples/output/rule_fixes/regression',
        'python -m satval_rules.exhaustive --xsb --out-dir examples/output/rule_fixes/exhaustive',
        'python -m satval_rules.direct_audit --manifest examples/output/rule_fixes/exhaustive/manifest.json --out-dir examples/output/rule_fixes/direct',
        'python -m satval_rules.audit_followups --manifest examples/output/rule_fixes/exhaustive/manifest.json --out-dir examples/output/rule_fixes/followups',
        'python -m satval_project.verify --with-mulval --through-editor --out-dir examples/output/rule_fixes/roundtrip',
        'python -m satval_rules.repair_report',
    ]
    source_files = [*Path(__file__).parent.glob('*.py'), *ROOT.glob('tests/test_*audit*.py'),
                    ROOT/'satval_input_generator/main.py', ROOT/'satval_project/validation.py']
    write_json(out/'reproducibility.json', dict(rules_sha256=digest,
        source_hashes={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in source_files},
        evidence_sha256=hashlib.sha256(compressed).hexdigest(), commands=commands,
        docker_image=roundtrip['docker_image'], raw_output_directory=str(raw.relative_to(ROOT))))
    esc = html.escape
    rule_rows = ''.join(f'<tr id="r{r["id"]}"><td>R{r["id"]:04d}<br>L{r["source_line"]}</td>'
        f'<td>{esc(r["technique"] or "Helper")}<br><code>{esc(r["head"])}</code></td>'
        f'<td>통과</td><td>{r["isolated_removals_blocked"]}/{r["isolated_removals"]}</td>'
        '<td>'+(' · '.join(f'<a href="#{key}">{key}</a>' for key in r['repaired_issues']) or '기존 규칙')+'</td>'
        f'<td><details><summary>규칙·입력·제거 결과</summary><pre>{esc(r["head"]+" :-\n"+r["body"])}</pre>'
        f'<pre>{esc(chr(10).join(f+"." for f in r["witness"]["facts"]))}</pre>'
        f'<pre>{esc(json.dumps(r["full_input_removals"], ensure_ascii=False, indent=2))}</pre></details></td></tr>' for r in coverage)
    articles = ''
    for f in repairs:
        links = ', '.join(f'<a href="#r{rid}">R{rid:04d}</a>' for rid in f['current_rules'])
        articles += f'<article id="{f["id"]}"><p class="small">{f["id"]} · 수정 및 재검증 완료 · {links}</p>'
        articles += f'<h3>{esc(f["title"])}</h3><p><b>원인:</b> {esc(f["original_cause"])}</p>'
        articles += f'<p><b>적용:</b> {esc(f["applied"])}</p><p><b>확인:</b> {esc(f["acceptance"])}</p>'
        articles += f'<details><summary>{len(f["cases"])}개 사례 · {f["assertions"]}개 판단 통과 — 전체 입력과 질의</summary>'
        for c in f['cases']:
            articles += f'<h4>{esc(c["id"])}</h4><pre>{esc(chr(10).join(x+"." for x in c["facts"]))}</pre>'
            articles += '<p>참 확인: <code>'+esc('; '.join(c['yes']) or '—')+'</code><br>거짓 확인: <code>'+esc('; '.join(c['no']) or '—')+'</code></p>'
        articles += '</details></article>'
    triprows = ''.join(f'<tr><td>{esc(c["case"])}</td><td>{c["graph_nodes"]} / {c["graph_edges"]}</td>'
        f'<td>{c["raw_proof_scenarios"]} / {c["unique_attack_scenarios"]}</td><td>모두 동일</td></tr>' for c in roundtrip['cases'])
    cc = summary['case_kinds']
    outcomes = summary['full_removal_outcomes']
    body = f'''<section><h2>수정 결과</h2><p>앞선 전수 검증에서 발견한 A01–A06을 운영 규칙과 입력 검증에 반영했습니다.
    기존 489개 중 21개를 수정하고, 중복·우회 분기 4개를 통합하고, 식별자를 보존하는 보조 규칙 등 16개를 추가하여 <b>501개</b>가 됐습니다. SPARTA 기법 ID 125개는 유지합니다.</p>
    <div class="cards"><div class="card"><b>6 / 6</b>보고된 문제 수정</div><div class="card"><b>{len(coverage)}</b>규칙 성립 재검증</div><div class="card"><b>{len(joins):,}</b>연결 후보 전수 분류</div><div class="card"><b>2 / 2</b>DFD 왕복 분석 동일</div></div>
    <p class="small">원인에 적힌 R 번호는 <a href="../rule-exhaustive-2026-11-05/report.html">수정 전 489개 감사</a>의 번호입니다. 각 항목 링크와 아래 전수표는 현재 501개 번호입니다.
    <a href="changes.json">변경 내역</a> · <a href="old-to-new-rules.json">번호 대응표</a></p></section>
    <nav><a href="#fixes">6개 수정</a><a href="#checks">검증 결과</a><a href="#rules">501개 전수표</a><a href="#inputs">기존 입력에 미치는 영향</a><a href="#reproduce">재현</a></nav>
    <section id="fixes"><h2>원인과 반영 내용</h2>{articles}</section>
    <section id="checks"><h2>실행 검증</h2><table><tr><th>검사</th><th>결과</th></tr>
    <tr><td>모든 규칙의 primitive 입력부터 성립</td><td>{len(coverage)} / {len(coverage)} · 원본 술어를 사용한 XSB 교차 실행도 통과</td></tr>
    <tr><td>직접 전제조건 하나씩 제거·거짓화</td><td>{cc['local_premise_removal']:,}개 모두 해당 규칙 차단</td></tr>
    <tr><td>전체 규칙에서 증명의 입력 제거</td><td>{cc['full_support_removal']:,}개 · 남은 대체 증명은 별도 실행으로 확인</td></tr>
    <tr><td>전체 연결 후보</td><td>3,268개 성립 · 208개 상수 불일치 · 9개 고정 분류 조건에 의해 제외 · 미분류 0개</td></tr>
    <tr><td>연결 인자를 하나씩 바꾼 검사</td><td>{probes[('bound', False)]:,}개 결합 인자 불일치 거부 · {probes[('unconstrained', True)]:,}개 미사용 인자는 허용</td></tr>
    <tr><td>주 전수 검사 / 추가 분류</td><td>{summary['case_count']:,}개 사례, {summary['execution']['result_count']:,}개 관측 / {len(follow['cases']):,}개 사례, {follow['execution']['result_count']:,}개 관측</td></tr>
    <tr><td>원본 규칙 XSB 교차 검사</td><td>{len(coverage)}개 성립 사례 + 66개 수정 회귀 사례 · {direct['passed']:,}/{direct['assertions']:,}개 판단 통과</td></tr>
    <tr><td>기존 회귀·물리 예제·수정 사례</td><td>{regression['xsb']['case_count']}개 사례 · {regression['xsb']['passed_assertions']}/{regression['xsb']['assertions']}개 판단 통과</td></tr>
    <tr><td>Python / CLI / DFD API</td><td>{pytest['tests']}개 테스트 통과 · 기존 TestClient 의존성 폐기 예정 경고 1개</td></tr></table>
    <p>전체 입력 제거 시 {outcomes['branch_False_head_False_premise_False']:,}개는 해당 규칙과 head가 모두 차단됐습니다.
    {outcomes['branch_False_head_True_premise_False']}개는 다른 규칙으로 같은 head를 도출했고,
    {outcomes['branch_True_head_True_premise_True']}개는 남은 입력으로 같은 조건을 다시 도출했으며,
    {outcomes['branch_True_head_True_premise_False']}개는 다른 내부 인자로 해당 조건을 충족했습니다.
    입력 하나를 지우는 것은 그 조건의 모든 증명을 제거하는 것과 다릅니다. 각 남은 생산자와 삭제 입력을 전수표에 기록했습니다.</p>
    <h3>DFD ↔ static.P + scenario.yaml</h3><table><tr><th>예제</th><th>그래프 노드 / 간선</th><th>증명 경로 / 고유 공격 시나리오</th><th>왕복 전후 비교</th></tr>{triprows}</table>
    <p>현재 501개 규칙으로 원본 예제와 DFD 왕복본을 각각 분석했습니다. static.P, scenario.yaml, 생성 사실, 시간 증거, RF·ISL 표시, 공격 그래프, 증명 경로, 위험도가 동일합니다.
    과거 489개 규칙과 현재 501개 규칙의 결과가 무조건 같다는 의미는 아닙니다. 두 예제 입력은 이번 수정에서 변경하지 않았습니다.</p></section>
    <section id="inputs"><h2>기존 입력에 미치는 영향</h2><p>권한·읽기·활성화·데이터 출처를 생략한 모델에서 이전에 나오던 경로가 이제 차단될 수 있습니다.
    원하는 결과를 만들기 위해 조건을 무조건 추가하지 말고, 대상 설계에 근거한 조건만 입력해야 합니다.
    새 primitive는 추가하지 않았고 기존 exfilChannelData의 채널에 developer를 사용합니다. 새 중간 술어는 규칙이 계산하는 derived 상태입니다.</p>
    <p><a href="../rule-contracts.html">입력 계약과 구체 예</a> · <a href="../rule-audit-2026-11-05/source-rationale.html">SPARTA Description 대조 근거</a></p></section>
    <section id="rules"><h2>501개 규칙 전수표</h2><label for="filter">ID·기법·술어·입력 검색</label><input id="filter" placeholder="예: activatedMaliciousCode, A05, EXF"><p id="count">501개</p>
    <div class="scroll"><table id="coverage"><thead><tr><th>규칙 / 행</th><th>기법 / 후속조건</th><th>성립</th><th>조건 제거 차단</th><th>수정 관련</th><th>실행 증거</th></tr></thead><tbody>{rule_rows}</tbody></table></div></section>
    <section><h2>검증 범위</h2><p>모든 규칙과 모든 인접 생산자·소비자 후보를 검사하고 보고된 6개 문제의 반례를 차단했습니다.
    각 규칙의 가능한 모든 값·시간·시스템 구성에 대한 보편적인 정확성을 증명한 것은 아닙니다.
    합성 입력의 RF 물리 기회·권한·trigger는 논리 검사용 가정이며 실제 위성에서 측정한 증거가 아닙니다.
    같은 head를 만드는 다른 경로가 존재할 수 있으므로 전제조건의 필수성은 해당 분기 기준으로 해석해야 합니다.</p>
    <p>단일 공격자 제한과 NRS 호환을 위한 기존 IMP 표기는 유지됩니다. 동일 clause에 다른 설명·기법 라벨을 붙인 기존 중복 3쌍도 남아 있으며 이번 수정의 대상이 아닙니다.</p></section>
    <section id="reproduce"><h2>재현 및 증거</h2><pre>{esc(chr(10).join(commands))}</pre>
    <p>저장소의 가상환경 Python과 로컬 Docker wilbercui/mulval, XSB 3.6을 사용합니다.</p>
    <p><a href="summary.json">검증 요약</a> · <a href="repairs.json">6개 수정과 회귀 입력</a> · <a href="rule-coverage.json">501개 규칙</a> · <a href="join-coverage.json">3,485개 연결</a> ·
    <a href="complete-evidence.json.gz">전체 실행 증거</a> · <a href="rules.snapshot.P">검사한 규칙</a> · <a href="reproducibility.json">해시와 환경</a></p>
    <p class="small">규칙 SHA-256: <code>{digest}</code></p></section>'''
    page = f'''<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>SatVAL 규칙 수정 및 501개 전수 재검증</title><style>{STYLE}</style><header><p class="small">SatVAL · 2026-11-05 · A01–A06 repairs</p>
    <h1>규칙 수정 및 전수 재검증</h1><p>489 → 501개 · 실행·조건 제거·연결·DFD 왕복 분석</p></header><main>{body}</main>
    <script>document.getElementById('filter').addEventListener('input', e => {{const q=e.target.value.toLowerCase();let n=0;
    document.querySelectorAll('#coverage tbody tr').forEach(r=>{{r.hidden=!r.textContent.toLowerCase().includes(q);if(!r.hidden)n++;}});
    document.getElementById('count').textContent=n+'개';}});</script></html>'''
    (out/'report.html').write_text(page, encoding='utf-8')
    print(json.dumps({k: summary[k] for k in ('rule_count', 'edge_count', 'resolved_edges',
        'bound_argument_mismatches_rejected', 'reported_findings_fixed', 'pytest')}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
