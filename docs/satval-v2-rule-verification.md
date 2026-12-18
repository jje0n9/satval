# SPARTA v2 규칙 검증 결과

검증 대상은 `satval_rules_v2.P`와 `SPARTA_v2_rule_mapping_verified.xlsx`이다. 폐기 기법을 제외한 SPARTA 220개에 대해 `interaction_rule` 565개를 작성했다. 이 중 22개는 공통 상태를 만드는 helper다.

## 완료한 검사

| 검사 | 결과 | 검사의 의미 |
| --- | ---: | --- |
| 활성 TECH의 규칙 작성 | 220/220 | 각 TECH에 적어도 하나의 규칙과 원문 인용, URL, 매핑, 판단 근거가 있다. |
| MulVAL 정적 검사 | 오류 0 | 선언되지 않은 predicate, 생산자 없는 파생 상태, 묶이지 않은 head 변수, 중복 절이 없다. |
| 개별 규칙 XSB 증명 | 565/565 | 각 규칙의 본문이 합성 `static.P` 사실과 선행 규칙으로 성립한다. |
| 자연어 그래프 경로 XSB 증명 | 310/310 | 경로의 각 규칙 본문이 **동일한 합성 설정**에서 성립한다. 모드와 DFD 객체 ID의 충돌도 검사한다. |
| IMP까지 TECH별 경로 XSB 증명 | 184/220 | 34개는 기존 IMP 자연어 그래프 밖에 있고, 2개는 부분 키 비트만 얻는 결과라 연결을 보류했다. |
| 긍정·반례 XSB 사례 | 158/158 | 키 범위, 부분 키, 명령 PDU, 내부 내보내기 경로, 서로 다른 모듈, 버스 중재 등 선택한 위험 분기를 확인한다. |
| 실제 `static.P` 생성기 검사 | 통과 | 새 입력 종류를 생성하고 대응 규칙의 말단 사실로 전달하는 사례를 확인했다. |

엑셀의 `규칙 대응표`에는 **규칙 하나마다** 본문·결과·SPARTA 원문 문구·URL·H/M/L·판단 이유·실행 결과가 있다. `연결 검토`에는 선행 TECH에서 후행 TECH로 이어지는 Rule ID와 각 경로의 실행 판정이 있다. `IMP 도달 검토`에는 각 TECH에서 IMP까지 이어지는 한 경로와 보류 사유가 있다. `12개 연결 재검토`에는 기존에 빠졌던 연결의 재판정이 있다.

## 남긴 연결 3개

원래 자연어 그래프의 연결선 314개 중 310개는 실행 경로를 확인했고, 1개는 직접 효과로 보던 관계를 폐기했다. 다음 3개는 규칙을 억지로 잇지 않았다.

| 연결 | 이유 |
| --- | --- |
| `REC-0003.04 → RD-0003.02` | [REC-0003.04](https://sparta.aerospace.org/technique/REC-0003/04/)와 [RD-0003.02](https://sparta.aerospace.org/technique/RD-0003/02/)가 같은 인증 키 확보 행위를 다룰 수 있다. 동일 사본을 별도 획득 단계로 중복 계산하지 않는다. |
| [`EXF-0002.01`](https://sparta.aerospace.org/technique/EXF-0002/01/) → [`RD-0003.02`](https://sparta.aerospace.org/technique/RD-0003/02/) | 전력 흔적에서 추론한 **일부 키 비트**는 사용 가능한 완전한 인증 키와 다르다. |
| [`EXF-0002.04`](https://sparta.aerospace.org/technique/EXF-0002/04/) → [`RD-0003.02`](https://sparta.aerospace.org/technique/RD-0003/02/) | 시간 차이에서 추론한 **비밀의 비트**만으로 유효한 키 사본을 만들 수 없다. |

`REC-0003.04`의 **실제 명령 키 사본**은 별도 결과로 후속 공격에 사용할 수 있게 했다. 동일 사본을 `RD-0003.02`에서 다시 획득했다고 세지는 않는다. 전력·시간 측면 채널의 부분 비트 두 기법도 자체 규칙은 있으나, 유효한 전체 키를 만드는 후속 단계는 원문만으로 확정하지 않았다. 위 세 행은 특정 **기법 간 직접 연결**을 인정하지 않은 것이다.

## 해석 범위

XSB 증명은 규칙의 실행 가능성과 인자 결합을 확인한다. 합성 사실은 실제 위성의 설정이 아니다. `L`인 158개 규칙은 SPARTA 설명상 가능한 공격 분기를 구체화한 것이며 실제 성공을 보장하지 않는다. 엑셀 `추가 입력 값` 시트에는 기존 기본 규칙에 없던 선택값 51개가 표시된다. 실제 UI 입력으로 시나리오를 실행하기 전, 이 값들이 속성 패널 또는 시스템 계산에서 생성되는지 확인해야 한다.

재실행 순서: `python -m sparta_rules.build_v2`, `python -m sparta_rules.audit_v2`, `python -m sparta_rules.trace_graph_v2`, `python -m sparta_rules.verify_static_v2`, `python -m sparta_rules.prove_each_v2`, `python -m sparta_rules.verify_edges_v2`, `python -m sparta_rules.verify_v2`, `.venv\Scripts\python.exe -m sparta_rules.audit_gt_v2`, `python -m sparta_rules.v2_workbook_data`. XSB 검사는 로컬 Docker의 `wilbercui/mulval` 이미지를 사용한다.
