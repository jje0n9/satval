"""Publish the exhaustive audit, including limitations and unresolved findings."""
from __future__ import annotations
from collections import Counter
from pathlib import Path
import gzip,hashlib,html,json,platform,re
from .exhaustive import ROOT,write_json
from .witness import WitnessModel,variable

def findings():
    return [
      dict(id='A01',priority='높음',rules=[135,136,214],title='인증정보 보유가 실제 제어 경로 접근으로 바뀜',
           probe='unreachable_scoped_credential_creates_control_path',
           cause='R0135가 hasValidCredential/2만 소비합니다. credentialGrant의 서비스·역할 정보가 앞의 요약 규칙에서 사라졌고, 해당 사용자 노드에 로그인할 수 있는지도 검사하지 않습니다.',
           observation='접근할 수 없는 서비스의 viewer credential만 있어도 trustedUserControlPath와 user_segment 기회가 성립합니다. 동일 입력에서 authenticatedAccess는 거짓입니다.',
           fix='R0135의 출발 조건을 실제 reachable service에 대한 authenticatedRole로 바꾸고 해당 역할의 제어/전달 권한을 결합합니다. 이미 제어 중인 장치를 통한 경로가 필요하면 그것을 별도 분기로 표현합니다.',
           sketch='authenticatedRole(Att, UserNode, LoginService, Role),\noperationGrant(UserNode, Role, send_commands),\n% 기존 componentOf / hacl / networkServiceInfo / controlPlaneService 조건 유지',
           expectation='로그인 불가 또는 제어 권한 없는 계정은 차단. 접근 가능한 서비스의 허용된 역할은 유지. root나 CVE를 일괄 필수로 하지 않음.'),
      dict(id='A02',priority='높음',rules=[160],title='읽을 수 없는 명령 파일로 내부 버스 재전송 가능',
           probe='unreadable_recording_can_be_replayed_on_bus',
           cause='R0160은 replayArtifact(SrcComp, _Path, DstComp, Command)의 파일 존재·내용만 확인합니다. 파일 경로를 버리고 readableArtifact와 연결하지 않습니다.',
           observation='src에 user 실행 권한만 있고 protected_log 읽기 권한은 없는데 replayBus가 참입니다. readableArtifact는 거짓입니다.',
           fix='Path를 보존하고 같은 파일에 대한 readableArtifact(Att, SrcComp, Path)를 요구합니다. RF capturedCommand 분기와 같은 자료 접근 계약을 적용합니다.',
           sketch='replayArtifact(SrcComp, Path, DstComp, Command),\nreadableArtifact(Att, SrcComp, Path),\nreplayContextAllowed(DstComp, Command)',
           expectation='읽기 권한을 제거하면 재전송 불가. 동일 파일의 읽기 권한을 추가하고 버스·수용 조건이 맞으면 가능.'),
      dict(id='A03',priority='높음',rules=[162,182,186,187,188,475,476],title='코드 저장과 trigger 충족을 코드 실행으로 확대',
           probe='staged_inactive_code_reports_triggered_execution',
           cause='R0162와 R0187은 injectMaliciousCode와 trigger 조건으로 PNT/시간 실행을 표시하지만 코드 활성화 계약을 소비하지 않습니다. backdoor 기반 시간 분기도 설치 상태와 실행 가능한 implant를 구분할 필요가 있습니다.',
           observation='악성 코드가 저장됐지만 codeActivationPrivilege는 없는 입력에서 relativeTimeSequenceExec, timeSyncExec, pntGeofence가 참입니다. execCode(store,user/root)는 거짓입니다. 직접 재현 대상은 R0162·R0187이며 나머지는 같은 실행 의미를 쓰는 후속/유사 분기입니다.',
           fix='저장된 코드와 활성화된 악성 코드를 구분하는 중간 상태를 만들고, trigger 실행 규칙은 동일 코드의 활성화 상태를 소비하게 합니다. 인증 우회용 backdoor와 실행형 implant도 구분합니다.',
           sketch='activatedMaliciousCode(Att, Comp, Role) :-\n    injectMaliciousCode(Att, Comp),\n    codeActivationPrivilege(Comp, Role).\n% trigger 규칙은 activatedMaliciousCode와 triggerSatisfied를 함께 소비',
           expectation='저장·trigger만으로 실행 표시 불가. 활성화 경로와 실제 실행 역할이 명시된 경우에는 실행 표시. boot/hardware 경로는 해당 활성화 계약을 따로 연결.'),
      dict(id='A04',priority='높음',rules=[78,149],title='확보한 exploit과 공격할 취약 서비스의 식별자가 끊김',
           probe='wrong_exploit_and_service_create_host_opportunity',
           cause='obtainedExploit/2가 Vuln·Service를 버리고 R0149가 별개의 vulExists와 networkServiceInfo를 결합합니다. 앞에서 확보한 exploit이 뒤의 원격 취약점과 동일하다는 제약이 없습니다.',
           observation='확보한 exploit은 offline_tool의 local_bug용인데, 별개의 other_parser 원격 취약점과 control_api 서비스가 있다는 이유로 hostSpacecraftOpportunity가 참입니다. 이 입력에서 실제 대상 실행 권한 획득까지 입증되는 것은 아닙니다.',
           fix='정보용 obtainedExploit/2는 유지할 수 있지만 실제 공격 분기는 대상·Vuln·Service를 보존하는 별도 술어를 소비해야 합니다. 도달한 RF/control 입력 handler와 취약 서비스도 일치시킵니다.',
           sketch='usableExploit(Att, Comp, Vuln, Service),\nvulExists(Comp, Vuln, Service, remoteExploit, Consequence),\nnetworkServiceInfo(Comp, Service, Proto, Port, Role),\nnetAccess(Comp, Proto, Port)\n% RF 경로는 실제 수신 handler와 이 Service의 매핑도 필요',
           expectation='서로 다른 CVE/서비스 조합은 차단. 확보한 exploit, 도달한 서비스, 대상 취약점이 일치하는 사례는 유지.'),
      dict(id='A05',priority='중간 · 경로 귀속',rules=[361,366,367,368,369,370,371,372,373,375,465],title='다른 경로에서 읽은 데이터가 현재 유출 기법에 귀속됨',
           probe='ground_exfil_path_inherits_other_sites_data',
           cause='compromisedGSExfil/2 등 일부 유출 요약 술어에서 Data·Path·채널이 사라집니다. 후속 theft가 전역 obtainedMissionData와 다시 결합하면서 다른 출처의 데이터를 섞습니다.',
           observation='GS에서 읽은 것은 status_data이고 science_data는 별도 archive에서 읽었는데, GS 유출 분기를 통해 science_data의 theft가 성립합니다. 데이터 취득 자체는 이미 참이므로 주된 문제는 공격 경로·SPARTA 기법 귀속입니다.',
           fix='각 유출 결과에 Data와 출처/채널 식별자를 보존하고 theft가 같은 경로의 Data를 소비하게 합니다. 단순히 이미 데이터를 보유했다는 요약과 특정 기법으로 취득했다는 증거를 구별합니다.',
           sketch='compromisedGSExfilData(Att, GS, Sat, Data) :-\n    compromiseGS(Att, GS), compLink(GS, Sat),\n    readableArtifact(Att, GS, Path),\n    dataArtifact(GS, Path, Sat, Data).\ntheft(Att, Sat, Data) :- compromisedGSExfilData(Att, GS, Sat, Data).',
           expectation='다른 사이트에서 취득한 Data는 GS 경로의 증거가 되지 않음. 각 채널을 통한 실제 Data 취득은 유지. 같은 패턴의 다른 EXF 분기도 함께 점검.'),
      dict(id='A06',priority='중간 · 입력 검증',rules=[392],title='RF 단말의 잘못된 isl 방향 값이 ISL 연결로 수용됨',
           probe='rf_terminal_typo_is_accepted_as_isl',
           cause='RF용 compLinkCapable 분기의 Dir이 제한되지 않고 rfEndpoint의 방향 값도 import/CLI에서 검증하지 않습니다.',
           observation='rfEndpoint(tx,isl), rfEndpoint(rx,isl)를 입력하면 islEndpoint 없이도 ISL compLinkCapable이 참입니다. 기존 e02에 잘못된 rfEndpoint를 추가한 Project.validate 검사에서도 오류가 없었습니다.',
           fix='RF 분기를 uplink/downlink로 제한하고, CLI와 DFD import가 같은 enum 검증을 사용하게 합니다. ISL 단말은 islEndpoint 또는 명시적인 ISL 서비스 계약으로만 분류합니다.',
           sketch='% RF helper: uplink / downlink 두 값만 허용\n% RF 입력 검증: rfEndpoint(Component, Direction), Direction ∈ {uplink, downlink}\n% ISL helper: islEndpoint(Src), islEndpoint(Dst)',
           expectation='잘못된 방향은 입력 오류로 표시. 올바른 RF 경로와 ISL 단말 간 경로는 유지. 실제 ISL 물리 계산 결과를 정적 사실로 고정하지 않음.')
    ]

STYLE='''*{box-sizing:border-box}body{margin:0;background:#f3f6fa;color:#172e40;font:15px/1.75 system-ui,"Malgun Gothic",sans-serif}header,main{max-width:1250px;margin:auto;padding:28px}header{padding-top:46px}h1{font-size:34px;line-height:1.3}h2{font-size:23px}h3{font-size:19px}section,article{background:white;border:1px solid #d6e0e9;border-radius:10px;padding:24px;margin-bottom:22px}article{margin:20px 0}a{color:#087183;text-underline-offset:3px}.cards{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}.card{padding:17px;background:#e8f3f1;border-radius:8px}.card b{display:block;font-size:25px}.warn{background:#fff3df;border-left:5px solid #bf7419;padding:16px}.small{font-size:13px;color:#526c7f}table{width:100%;border-collapse:collapse;font-size:13px}th,td{padding:10px;text-align:left;border-bottom:1px solid #e0e7ee;vertical-align:top}th{background:#eef3f7;position:sticky;top:0}pre{white-space:pre-wrap;word-break:break-word;background:#f0f5f8;padding:16px;border-radius:6px}code,pre{font:12px/1.7 Consolas,monospace}code{overflow-wrap:anywhere}.scroll{overflow:auto;max-height:650px}input{font:inherit;width:100%;padding:10px;border:1px solid #aabcca;border-radius:5px}summary{cursor:pointer;font-weight:600}nav{display:flex;flex-wrap:wrap;gap:18px}li{margin:7px 0}@media(max-width:750px){header,main{padding:18px}.cards{grid-template-columns:repeat(2,1fr)}h1{font-size:27px}section{padding:16px}}'''

def main():
    if hashlib.sha256((ROOT/'SatVAL_rules.P').read_bytes()).hexdigest() != 'f9b988660e61b8955c39e616b6963eb09b632816377293ffe86ead4c5511977b':
        raise ValueError('This is the frozen pre-fix 489-rule report. Use satval_rules.repair_report for the repaired rules.')
    out=ROOT/'docs/rule-exhaustive-2026-11-05';out.mkdir(exist_ok=True)
    raw=ROOT/'examples/output/rule_exhaustive'
    data=json.loads((raw/'manifest.json').read_text(encoding='utf-8'))
    summary=json.loads((raw/'summary.json').read_text(encoding='utf-8'))
    direct=json.loads((ROOT/'examples/output/rule_exhaustive_direct/verification.json').read_text(encoding='utf-8'))
    follow=json.loads((ROOT/'examples/output/rule_exhaustive_followups/verification.json').read_text(encoding='utf-8'))
    text=(ROOT/'SatVAL_rules.P').read_text(encoding='utf-8');digest=hashlib.sha256(text.encode()).hexdigest()
    assert digest==data['rules_sha256']==direct['rules_sha256']==follow['rules_sha256']
    for result in [summary['execution'],follow['execution'],direct]:
        assert not result['failures'] and not result['missing'] and not result['errors'] and not result['returncode']
    m=WitnessModel(text);fs=findings();byid={c['id']:c for c in data['cases']}
    followmap={c['original']:c for c in follow['cases'] if 'original' in c}
    resolutions={e['edge']:e for e in follow['resolutions']}
    findings_by_rule={r:[f['id'] for f in fs if r in f['rules']] for r in range(1,490)}
    coverage=[]
    for r in data['rules']:
        local=[byid[c] for c in r['local_cases']];full=[byid[c] for c in r['full_cases']]
        omissions=[]
        for c in full:
            if c['kind']!='full_support_removal':continue
            explanation=followmap.get(c['id'])
            omissions.append(dict(premise=c['premise'],removed=c['removed'],results=c['results'],
                remaining_producers=[k for k,v in explanation['results'].items() if v] if explanation else []))
        coverage.append(dict(id=r['id'],source_line=r['line'],technique=r['technique'],head=r['head'],body=r['body'],description=r['description'],
            isolated_positive=local[0]['results']['hit'],isolated_removals=len(local)-1,
            isolated_removals_blocked=sum(not c['results']['hit'] for c in local[1:]),
            primitive_positive=full[0]['results'],witness=r['witness'],full_input_removals=omissions,findings=findings_by_rule[r['id']]))
    joins=[];probe_counts=Counter()
    for e in data['edges']:
        row={k:v for k,v in e.items() if k not in ('cases','witness')}
        row['resolution']=resolutions[e['id']]['status'] if e['id'] in resolutions else 'primitive_supported_pair'
        row['probes']=[]
        for cid in e.get('cases',[]):
            c=byid[cid]
            if c['kind']=='edge_argument_mismatch':
                h,b=m.rules[e['consumer']-1];arg=b[e['premise']].args[c['argument']]
                uses=sum(t.args.count(arg) for t in [h,*b]);free=variable(arg) and uses==1
                accepted=c['results']['consumer'];probe_counts[('unconstrained' if free else 'bound',accepted)]+=1
                row['probes'].append(dict(argument=c['argument'],unconstrained=free,accepted=accepted))
            else:row[c['kind']]=c['results']
        joins.append(row)
    summary.update(audit_completed=True,semantically_clean=False,unresolved_searches=0,
        conclusion='Every clause has an executable primitive witness; all candidate pairs were classified. Six semantic/input-contract findings remain; production rules were not changed.',
        resolved_edges=dict(Counter(j['resolution'] for j in joins)),
        bound_argument_mismatches_rejected=probe_counts[('bound',False)],unconstrained_arguments_accepted=probe_counts[('unconstrained',True)],
        unexpected_bound_argument_acceptances=probe_counts[('bound',True)],
        direct_execution={k:v for k,v in direct.items() if k!='cases'},followup_execution=follow['execution'],
        findings=fs,python=platform.python_version(),production_rules_modified=False,
        scope=['One synthesized primitive-supported witness per clause, plus every immediate premise and every syntactic producer/consumer candidate.',
               'Argument probes change one argument at a time. They are not enumeration of every value combination.',
               'Synthetic physical/permission/trigger facts express model assumptions, not measured spacecraft feasibility.',
               'A passing structural/operational audit is not independent proof of all SPARTA semantics; confirmed semantic counterexamples are reported separately.'])
    # Preserve complete machine-readable evidence compactly, without repeating
    # the 489-rule program in every exported fixture.
    evidence={'manifest':data,'followups':follow,'direct':direct}
    compressed=gzip.compress(json.dumps(evidence,ensure_ascii=False,separators=(',',':')).encode(),mtime=0)
    (out/'complete-evidence.json.gz').write_bytes(compressed)
    (out/'rules.snapshot.P').write_text(text,encoding='utf-8',newline='\n')
    write_json(out/'summary.json',summary);write_json(out/'rule-coverage.json',coverage);write_json(out/'join-coverage.json',joins)
    write_json(out/'findings.json',fs)
    write_json(out/'counterexamples.json',[c for c in direct['cases'] if c['kind']=='semantic_counterexample'])
    source_files=[*Path(__file__).parent.glob('*.py'),ROOT/'tests/test_exhaustive_audit.py']
    write_json(out/'reproducibility.json',dict(rules_sha256=digest,
        source_hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in source_files},
        evidence_sha256=hashlib.sha256(compressed).hexdigest(),
        commands=['python -m satval_rules.exhaustive --xsb','python -m satval_rules.direct_audit','python -m satval_rules.audit_followups','python -m satval_rules.audit_report'],
        raw_output_directories=['examples/output/rule_exhaustive','examples/output/rule_exhaustive_direct','examples/output/rule_exhaustive_followups']))
    esc=html.escape
    rule_rows=''.join(f'<tr id="r{r["id"]}"><td>R{r["id"]:04d}<br>L{r["source_line"]}</td><td>{esc(r["technique"] or "Helper")}<br><code>{esc(r["head"])}</code></td><td>확인</td><td>{r["isolated_removals_blocked"]}/{r["isolated_removals"]}</td><td>'+(' · '.join(f'<a href="#{f}">{f}</a>' for f in r['findings']) or '별도 반례 미지정')+f'</td><td><details><summary>규칙·입력</summary><pre>{esc(r["head"]+" :-\n"+r["body"])}</pre><pre>{esc(chr(10).join(f+"." for f in r["witness"]["facts"]))}</pre></details></td></tr>' for r in coverage)
    articles=''
    for f in fs:
        probe=next(c for c in direct['cases'] if c['id']==f['probe'])
        articles+=f'<article id="{f["id"]}"><p class="small">{f["id"]} · {f["priority"]} · '+', '.join(f'<a href="#r{r}">R{r:04d}</a>' for r in f['rules'])+f'</p><h3>{esc(f["title"])}</h3><p><b>원인</b> {esc(f["cause"])}</p><p><b>재현 결과</b> {esc(f["observation"])}</p><p><b>수정 방법</b> {esc(f["fix"])}</p><pre>{esc(f["sketch"])}</pre><p><b>수정 후 검사 기준</b> {esc(f["expectation"])}</p><details><summary>독립 반례의 입력과 관측값</summary><pre>{esc(chr(10).join(x+"." for x in probe["facts"]))}</pre><p>현재 참으로 관측: <code>{esc("; ".join(probe["yes"]))}</code></p><p>현재 거짓으로 관측: <code>{esc("; ".join(probe["no"]))}</code></p></details></article>'
    body=f'''<section><h2>전수 실행 검사는 완료됐지만, 추가 수정이 필요합니다</h2><div class="cards"><div class="card"><b>489 / 489</b>원시 입력에서 성립 확인</div><div class="card"><b>1,492 / 1,492</b>분리한 규칙의 조건 제거 시 차단</div><div class="card"><b>3,391개</b>모든 연결 후보 분류</div><div class="card"><b>6개 문제</b>독립 반례로 재현</div></div><p class="warn">이번 검증은 전수 <b>실행·연결 검사</b>입니다. 규칙이 실행된다는 것과 보안 의미가 올바르다는 것은 다릅니다. 아래 6개 문제는 현재 규칙에서 재현되므로, 전체를 정상이라고 판정하지 않습니다. 운영 SatVAL_rules.P는 변경하지 않았습니다.</p><nav><a href="#scope">검사 방법</a><a href="#joins">연결 결과</a><a href="#findings">문제와 수정안</a><a href="#rules">489개 전수표</a><a href="#reproduce">재현 방법</a></nav></section>
<section id="scope"><h2>무엇을 어떻게 검사했는가</h2><ol><li><b>각 규칙의 성립:</b> 489개 각각의 body를 primitive까지 거슬러 올라가 합성 입력을 만들었습니다. 필요한 derived 사실을 정답으로 주입하지 않고 전체 규칙으로 추론했습니다. 표식용 실행 검사 후, 원본 술어·원본 규칙으로도 각 head와 body 성립을 다시 확인했습니다.</li><li><b>각 직접 전제조건:</b> 다른 규칙을 제외한 상태에서 전제조건 1,492개를 하나씩 제거/거짓화했으며 해당 규칙은 모두 차단됐습니다. satvalDistinct는 입력 사실이 아니라 비교식이므로 두 값을 같게 만드는 검사입니다.</li><li><b>전체 규칙에서 입력 제거:</b> 1,470개 검사에서는 선택한 증명의 원시 입력 묶음을 제거했습니다. 고정 사전·비교식처럼 삭제할 가변 입력이 없는 조건은 이 단계 대상에서 제외하고 앞 단계에서 검사했습니다.</li><li><b>후속조건 → 다음 전제조건:</b> 술어명·인자 수가 같은 모든 생산자 규칙과 소비자 조건 위치를 열거했습니다. 같은 규칙에 동일 술어가 두 번 있으면 두 위치를 따로 검사했습니다. 그래서 signature 단위 3,351개보다 많은 3,391개입니다. 상수, 공유 변수, 실제 primitive 경로까지 확인했습니다.</li><li><b>인자 혼동:</b> 7,914개 검사에서 생산자 출력 인자 하나씩을 바꿨습니다. 소비자가 결합에 사용하는 6,799개는 모두 거부됐고, 소비자가 애초에 버리는 1,115개는 수용됐습니다. 버려진 정보가 실제로 필요한지 추적해 의미적 문제를 찾았습니다.</li></ol><p>주 검사 18,335개에서 28,245개 관측값을 기록했습니다. 추가 분류 237개에서 894개 관측값, 원본 규칙 교차 실행 489개와 반례 6개에서 1,001개 검사를 확인했습니다. 누락 결과나 XSB 오류는 없습니다. <b>반례 검사가 통과했다는 것은 문제를 재현했다는 뜻이며, 수정됐다는 뜻이 아닙니다.</b></p></section>
<section id="joins"><h2>연결과 조건 제거 결과</h2><table><tr><th>연결 후보 분류</th><th>개수</th><th>의미</th></tr><tr><td>primitive부터 해당 생산자·소비자까지 성립</td><td>3,235</td><td>구체 인자를 보존한 합성 사례를 XSB로 확인</td></tr><tr><td>상수 불일치</td><td>145</td><td>예: user 결과를 root 전용 조건에 연결. 분리 실행에서도 소비자 차단 확인</td></tr><tr><td>고정 분류 사전에서 제외</td><td>9</td><td>software_design을 nonSoftwareSupplyChainFacet 분기로 보내는 조합. 정상적인 제외이며 별도 software 분기는 존재</td></tr><tr><td>잘못된 RF 방향 입력이 있어야 성립</td><td>2</td><td>RF 단말을 isl로 입력하면 수용됨. A06 입력 검증 문제로 분류</td></tr></table><p>최초 합성에서 남았던 11개 연결은 추가 검사로 위의 9개와 2개로 모두 분류했습니다. 탐색 한도 초과를 불가능 판정으로 처리하지 않았습니다.</p><table><tr><th>전체 규칙에서 입력 제거 후</th><th>검사 수</th><th>해석</th></tr><tr><td>해당 규칙과 최종 head 모두 차단</td><td>1,389</td><td>검사 입력에서 다른 증명도 없음</td></tr><tr><td>해당 규칙은 차단, 같은 head는 다른 규칙으로 유지</td><td>60</td><td>남은 생산자 규칙 ID를 추가 실행으로 기록</td></tr><tr><td>동일한 조건이 남은 입력으로 다시 성립</td><td>9</td><td>예: RF endpoint 선언을 지워도 송수신 속성으로 다시 도출</td></tr><tr><td>다른 내부 인자로 해당 조건을 충족</td><td>12</td><td>예: 하나의 service 항목을 지워도 같은 대상의 다른 일치 service가 남음</td></tr></table><p>한 증명의 입력을 지우는 것과 그 조건의 모든 증명을 없애는 것은 다릅니다. 따라서 결과가 남는 81개를 일괄 오류로 판정하지 않았습니다. 구체적인 남은 규칙과 삭제 입력은 <a href="rule-coverage.json">rule-coverage.json</a>에 기록했습니다.</p></section>
<section id="findings"><h2>확인한 문제와 수정 방법</h2><p>규칙 ID는 이 스냅샷의 순번이며, 이전 감사 문서의 행 번호와 다릅니다. 실행 반례는 <a href="counterexamples.json">counterexamples.json</a>, 구조화된 수정안은 <a href="findings.json">findings.json</a>에 있습니다. 코드 조각은 검토용 설계안이며 그대로 운영 규칙에 적용한 상태가 아닙니다.</p>{articles}</section>
<section id="rules"><h2>489개 규칙 전수표</h2><p>각 규칙의 원문, primitive 입력, 조건 삭제 결과와 관련 문제를 확인할 수 있습니다. ‘별도 반례 미지정’은 의미적 완전성이 증명됐다는 뜻이 아닙니다.</p><label for="filter">ID·기법·술어·입력 검색</label><input id="filter" placeholder="예: R0160, replayBus, EX-0008"><p id="count">489개</p><div class="scroll"><table id="coverage"><thead><tr><th>규칙 / 행</th><th>기법 / 후속조건</th><th>성립</th><th>조건 제거 차단</th><th>관련 문제</th><th>근거</th></tr></thead><tbody>{rule_rows}</tbody></table></div></section>
<section><h2>검증이 보장하는 범위</h2><p>모든 규칙을 대상으로 성립 사례와 조건 제거, 모든 인접 연결 후보를 검사했습니다. 하지만 각 규칙에 가능한 모든 값·시간·시스템 구성을 열거한 것은 아닙니다. 합성 fixture의 linkCapable·trigger·권한 사실은 논리 검사용 가정이며 실제 위성의 물리적 가능성이나 실제 취약점 존재를 확인한 증거가 아닙니다.</p><p>독립적인 SPARTA 의미 검토는 <a href="../rule-audit-2026-11-05/source-rationale.html">앞선 Description 대조 문서</a>를 함께 봐야 합니다. 이번 결과는 그 검토를 대체하지 않으며, 이번에 발견한 6개는 이전 수정에 남아 있던 누락 또는 정보 손실입니다. 단일 공격자 범위와 기존 IMP 표기의 호환성 제한도 유지됩니다.</p></section>
<section id="reproduce"><h2>재현 및 증거</h2><pre>.\\.venv\\Scripts\\python.exe -m satval_rules.exhaustive --xsb
.\\.venv\\Scripts\\python.exe -m satval_rules.direct_audit
.\\.venv\\Scripts\\python.exe -m satval_rules.audit_followups
.\\.venv\\Scripts\\python.exe -m satval_rules.audit_report</pre><p>로컬 Docker의 wilbercui/mulval 및 XSB 3.6을 사용했습니다. 명령은 기본 examples/output 경로에 원시 로그와 fixture를 생성합니다. 도구가 추가한 시험 코드의 기본 동작은 tests/test_exhaustive_audit.py로 검사합니다.</p><ul><li><a href="summary.json">전체 요약 JSON</a> · <a href="rule-coverage.json">489개 규칙별 증거</a> · <a href="join-coverage.json">3,391개 연결별 증거</a></li><li><a href="complete-evidence.json.gz">전체 입력·질의·관측 결과 압축본</a> · <a href="rules.snapshot.P">검사한 규칙 스냅샷</a> · <a href="reproducibility.json">파일 해시와 실행 명령</a></li></ul><p class="small">검사 대상 SHA-256: <code>{digest}</code><br>운영 규칙과 두 예제의 입력은 이번 검사에서 변경하지 않았습니다. 웹 분석 화면 연결도 진행하지 않았습니다.</p></section>'''
    page=f'<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>SatVAL 489개 규칙 전수 검증</title><style>{STYLE}</style><header><p class="small">SatVAL · 2026-11-05 · Clause and connection audit</p><h1>489개 규칙 전수 검증</h1><p>성립 · 조건 제거 · 후속조건 연결 · 발견한 문제와 수정안</p></header><main>{body}</main><script>const f=document.getElementById("filter");f.addEventListener("input",()=>{{const q=f.value.toLowerCase();let n=0;document.querySelectorAll("#coverage tbody tr").forEach(r=>{{r.hidden=!r.textContent.toLowerCase().includes(q);if(!r.hidden)n++;}});document.getElementById("count").textContent=n+"개";}});</script></html>'
    (out/'report.html').write_text(page,encoding='utf-8')
    print('Published',out,'with 489 rule records, 3391 joins, and 6 findings.')

if __name__=='__main__':main()
