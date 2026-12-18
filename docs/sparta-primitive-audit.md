# SPARTA 공격 그래프 primitive 전수 검토

> **실행 가능성 판정:** 이 문서는 predicate의 뜻과 인자를 정한 설계 계약이다. 44개 말단 코드가 현재 생성기에서 실제로 생산되는지는 [primitive 전체 말단 재검토](sparta-primitive-readiness.md)를 우선 적용한다. 특히 아래 C03~C06의 구현 전 설명은 새 생성기 이후의 상태가 아니다.

2026-12-05 기준. 이 문서는 [이전 predicate 초안](sparta-static-p-predicate-contract.md)을 대체한다. 실제 선언은 [새 SPARTA primitive 파일](../sparta_rules/primitive_declarations.P)에 둔다. 범위는 [공격 그래프 계약](sparta-graph-static-final.md)의 44개 활성 말단 코드와 제거된 4개 코드, [화면 입력 스키마](../tmp/sparta-xlsx-review-20261202/static-schema-v3.json)의 33개 입력·계산 항목이다. 기존 1,255개 경로는 **조건부 도식**이며 이 문서는 그 성공을 선언하지 않는다. S05 전수 검토·exploit 적용 경계·C03~C06 생산 가능성은 [primitive 말단 폐쇄 검토](sparta-primitive-closure.md)에 기록한다.

## MulVAL 원본에서 확인한 경계

[MulVAL `interaction_rules.P`](https://github.com/risksense/mulval/blob/master/kb/interaction_rules.P)는 `primitive(...)`와 `derived(...)`를 구별하고, `interaction_rule((Head :- Body), rule_desc(...))`에서 여러 primitive·derived 사실을 결합해 새 상태를 만든다. `attackGoal/1`은 `meta`다. 원본에서 `hacl`과 `attackerLocated`가 `netAccess`를 만들고, `netAccess`는 서비스 조건·취약점 등과 결합된 뒤 `execCode`로 이어진다. 따라서 DFD 화살표, 공격자 Entry, 저장소 존재를 각각 침입·명령 수락·자료 보유로 취급하지 않는다. [3host 입력 예](https://github.com/risksense/mulval/blob/master/testcases/3host/input.P)도 입력 사실과 `attackGoal(execCode(...))` 질의를 분리한다.

여기서 **primitive**는 UI에서 선택했거나 시스템·시나리오 계산기가 시작 전에 검증해 `static.P`에 쓴 ground fact다. 공격자가 선행 TECH로 얻은 접근권·자료·장비, 명령 수락, Safe 전환, 측면 채널 관측 가능, IMP 효과는 `derived`다. 같은 predicate를 양쪽으로 선언하지 않는다. 화면 표시 이름이 아닌 고정 객체 ID를 인자로 쓴다. 값이 미확인이면 긍정·부정 fact를 모두 만들지 않는다.

## 채택할 primitive 목록

| Predicate | 출처 | 한 fact가 뜻하는 것과 제한 |
| --- | --- | --- |
| `asset(Asset,Kind)` | DFD 그룹 | 위성·지상국·협력기관 등 시스템 자산. 공격자는 DFD 자산이 아니다. |
| `componentOf(Unit,Asset)` | DFD 배치 또는 공격자 장비 장착 설정 | 프로세스·저장소의 소속. 공격자 탭에서 계측 장비가 공격 위성에 장착된 관계도 같은 구조 predicate로 표현하지만 공격자를 DFD에 그리지는 않는다. |
| `role(Unit,Role)` | 스텐실 자동 매핑 또는 Generic 요소의 선택 | `com`, `cdh`, `payload`, `store` 등 역할. 사용자 지정 이름과 무관하다. |
| `func(Unit,Action)` | 스텐실 기본 기능 또는 해당 요소의 선택 | 실제 기능. 명령으로 호출 가능한 동작을 선택하면 Action 값을 `data_export_by_command`처럼 **호출 방식이 명확한 코드**로 출력한다. 기능 존재는 실행 결과가 아니다. 별도 `commandCallable/2`는 만들지 않는다. |
| `flow(Flow,From,To)` | DFD의 화살표 | 방향 있는 **설계 흐름** 하나. 중간 요소가 있으면 화살표마다 fact를 낸다. |
| `flowKind(Flow,Kind)` | 해당 화살표 유형 | `uplink`, `downlink`, `crosslink`, `intra_segment`, `ground_to_ground`, `user_io`, `environment_signal`, `generic`. |
| `carries(Reference,DataKind)` | 화살표 속성 또는 계산된 지상 경로 | 직접 Flow에는 사용자가 선택한 내용 종류를 붙인다. 여러 Flow를 잇는 Route에는 모든 구간에서 전달 가능한 내용 종류의 교집합만 계산해 붙인다. Route ID와 그 구성 Flow 목록은 계산 근거에 남긴다. |
| `flowProtection(Flow,Feature,State)` | 해당 화살표 속성 | `command_auth`, `content_encryption`, `bus_source_auth`의 `used/not_used`. `unknown`은 출력하지 않는다. 보호 상태만으로 공격 성공·실패를 결정하지 않는다. |
| `stores(Store,DataKind,Subject)` | DFD 저장소의 데이터 종류 | 어느 저장소에 **어느 위성·자산에 관한** 자료가 있는가. 존재만 뜻한다. 공격자가 읽거나 확보했다는 뜻이 아니다. 후속 기법이 정확한 빌드 대조를 요구하는 경우에만 `software_build_manifest` 종류를 선택한다. 제품명·버전 문자열 자체를 입력받지 않는다. |
| `publiclyAvailable(Subject,DataKind)` | 공개 자료 목록 | 대상에 관한 공개 자료를 공격자가 열람할 수 있는 출처가 있다. 실제 수집은 REC 결과다. 공개 빌드 명세가 실제 있으면 `software_build_manifest` 종류를 선택할 수 있다. |
| `records(Store,Flow,DataKind)` | 원본 흐름을 확인한 저장 기록에만 | 기록이 어느 흐름에서 나왔는지 **후속 조건에서 실제로 구별할 때만** 사용. 원본 Flow와 재주입 Flow가 같아야 한다는 뜻은 아니다. |
| `hasInterface(Unit,Kind)` | 실제 물리·시험 인터페이스 속성 | 시험·디버그·도킹·전자부품 노출 등. 기능 `func/2`나 RF 흐름과 다르다. |
| `authProcessorFor(Processor,Flow)` | 측면 채널 분기의 명시적 연결 | 그 프로세서가 **그 명령 흐름의 인증을 처리**한다. 일반 열 영상 정보 추출에는 요구하지 않고 인증 자료 복원 가지에만 사용한다. |
| `groundRole(Station,Sat,Role)` | 지상국의 임무별 속성 | `primary/backup/provider` 등. 역할은 접촉·서비스 이용·침입의 증거가 아니다. |
| `toolTargetRole(Resource,Role)` | 초기 도구의 선택적 범위 | 도구가 겨냥하는 역할. **실제 대상 결함 존재나 exploit 성공을 입증하지 않는다.** 범위가 알려지지 않으면 생략한다. |
| `credentialScope(Resource,Service,Use)` | 공격자 가정 | 처음부터 가진 자격·키의 대상 서비스와 `login/read/command/schedule` 등 범위. 유효성은 사용자가 명시적으로 가정한 경우만. |
| `serviceRightScope(Resource,Provider,Use)` | 공격자 가정 | 계약·대여한 서비스의 `schedule/rf_receive/rf_transmit/data_egress/launch` 범위. 제공자 시스템 침입 권한과 다르다. |
| `initialControl(Resource,Type)` | 공격자 가정 | 종류가 Type인 장비·도구·자산·자격·서비스 이용권을 **시작 전에 이미** 통제한다. `resource/2`를 따로 출력하지 않는다. RD 이후 획득에는 쓰지 않는다. |
| `procurementOption(Resource,Provider,Type)` | 공격자 가정 | 종류가 Type인 자원·서비스를 해당 제공자에게서 조달할 수 있는 경로. 실제 획득·통제는 RD 결과다. `resource/2`를 따로 출력하지 않는다. |
| `entryPoint(Entry)` | 시나리오의 기존 DFD 요소 선택 | 공격자가 입력을 **시도할 접점**. 침해 성공이 아니다. Flow ID와 요소 ID를 혼용하지 않도록 Entry는 요소 ID로 고정한다. |
| `initialMode(Sat,Mode)` | 위성별 시나리오 시작 모드 | `pre_launch/operational/safe`. 공격으로 바뀐 현재 모드는 별도 derived 상태. |
| `safeCallable(Unit,Action)` | **그 Safe 가지가 필요하고 설계에서 확인된 경우만** 요소 속성 | 해당 동작이 Safe에서도 허용됨을 뜻한다. Operational에서 불가능하다는 뜻이 아니며, 이것만으로 Safe의 보호가 완화됐거나 공격 명령이 수락됐다고 할 수 없다. Action 값 자체가 ‘Safe에서 허용되는 복구 명령’으로 정의됐다면 중복 출력하지 않는다. |
| `safeModeFeature(Subject,Feature)` | 해당 명령 처리 **요소 또는 흐름**의 Safe 동작에서 실제로 알려진 차이만 선택 | `Subject`는 `cdh_a` 같은 처리 요소 또는 `uplink_a` 같은 기존 Flow ID다. `contingency_commands`, `maintenance_procedures`, `alternate_receiver`는 해당 요소, `authentication_relaxed`는 해당 명령 Flow에 붙인다. Safe 모드 선택만으로 자동 출력하지 않는다. 보호가 단지 ‘다르다’거나 미확인인 경우에는 `authentication_relaxed`를 출력하지 않는다. 모든 링크에 일괄 적용하지 않는다. |
| `operatedBy(Unit,Operator)` | 운영 주체가 물리 소속과 다른 호스티드 탑재체에만 | `componentOf(Payload,HostSat)`는 물리 호스트, `operatedBy(Payload,Partner)`는 운영 주체. 같은 자산이면 중복 fact를 요구하지 않는다. 운영 주체가 다르다는 사실만으로 권한·신뢰를 부여하지 않는다. |
| `scenarioEvent(Target,Event)` | 선택한 외부 사건 | 해당 대상에 대해 분석 기간에 확인한 우주기상·패스 전환 등. 시간 창 ID는 그래프에 싣지 않고 계산 근거에 둔다. 사건이 방어자 주의 분산을 이미 성공시켰다는 뜻이 아니다. |
| `link(From,To,Reference,Capability)` | DFD·시나리오 경로 계산 | **전달 기회**가 확인된 시작·끝 요소. RF/광 직접 접촉은 그린 Flow ID와 `rf_signal/rf_frame/optical_signal/optical_frame`, 지상 다중 홉은 계산된 Route ID와 `ground_network`를 쓴다. Route ID는 사용자가 입력하지 않으며 구성 Flow·방향·중간 요소의 `data_forward` 기능을 계산 근거에 보존한다. `link`만으로 서비스 로그인·명령 수락·침해는 성립하지 않는다. |
| `physicalOpportunity(Resource,Target,Kind)` | 시나리오 물리 계산 | 거리·시선·지향·시험 접근을 검증한 `laser_exposure/proximity/docking/intercept/thermal_observation` 등 기회. 자원 통제·실제 공격 결과와 별개다. |

`attackGoal(impact(Target,'IMP-0007')).` 같은 목표는 **meta 질의**이며 primitive가 아니다. 목표 요소와 IMP는 그 질의에 함께 넣는다. 공격자 자체는 DFD 스텐실이 아니다.

공격자 탭에서 위성을 처음부터 통제한다고 고르면 `initialControl(rogue_sat,satellite).`를 출력한다. `satellite`에 관측·재밍 능력을 합친 임의의 Type을 만들지 않는다. 위성에 실린 수신기·송신기·재머 등은 공격자 자산의 장비 설정에서 선택하고, 시나리오 계산이 그 장비와 궤도·대상 조건을 함께 확인해 `link/4` 또는 `physicalOpportunity/3`을 출력한다. 별도 장비를 독립적으로 보유한 경우에는 `initialControl(receiver_a,receiver).`처럼 기록한다. 나중에 조달할 자원은 `procurementOption(Asset,Provider,Type)`만 출력하고 RD TECH 결과가 실제 통제를 만든다. 별도 `resource/2` fact는 없다.

## 모든 시작 코드의 매핑

| 코드 | primitive 또는 처리 | 검토 결과 |
| --- | --- | --- |
| A01 | `entryPoint/1`, 목표 `attackGoal/1` | Entry와 목표·IMP를 분리한다. 목표는 meta. |
| A02·A03·A04·A05 | `initialControl/2`; 계산된 `link/4` | 수신기·송신기·재머·스푸퍼의 Type으로 초기 능력을 표현. 별도 `resourceCapability` 체크 없음. |
| A06 | `initialControl/2`, 선택적 `toolTargetRole/2` | exploit·payload 보유는 실제 결함 적용의 증거가 아니다. |
| A07·A08·A09 | `initialControl/2`; 조건부 `physicalOpportunity/3` | 레이저/HPM·운동에너지·궤도/기만 자산. 물리 도달은 별도 계산. |
| A10 | `serviceRightScope/3`, `initialControl/2` | 이미 가진 이용권만 시작 사실. 조달 가능성은 A12. |
| A11 | `credentialScope/3`, `initialControl/2` | 초기 자격·키를 명시한 경우만. TECH로 확보한 자격은 derived. |
| A12 | `procurementOption/3` | 조달 가능 경로만. 소유·서비스 사용권은 RD 결과. |
| C01·C02 | `link/4` | RF 상향·하향 및 교차링크 접촉. 창별 노드를 복제하지 않는다. |
| C03 | `flow/3`, `carries/2`, 중간 `func(Unit,data_forward)`에서 계산한 `link/4`와 `carries/2` | Entry에서 목표까지 같은 데이터 종류가 방향대로 통과할 때 Route ID로 한 번 압축한다. `hacl`은 사용하지 않는다. 계산된 도달 기회는 권한·침해 결과가 아니다. |
| C04 | `groundRole/3` + 계산된 `link/4` | 기존 SatVAL의 지상국↔위성 접촉 창 계산을 재사용한다. 선택한 지상국·임무·DFD Flow ID에 연결하며, 운용 여부까지 확인된 경우에만 `link`를 출력한다. 현행 시나리오는 지상국 1개이고 운용 일정은 계산하지 않는다. |
| C05 | `physicalOpportunity/3` | 기존 궤도 위치·거리·시선 함수를 기하 계산에 재사용한다. 자산 종류·위치·작동 범위와 필요한 대상 인터페이스를 확인한다. 자산 통제는 시작 가정 또는 RD 결과와 rule에서 결합한다. RF 접촉만으로 레이저/HPM·도킹·충돌 가능성을 인정하지 않는다. |
| C06 | `initialControl/2` 또는 RD 통제 결과, `hasInterface/2`, `physicalOpportunity/3`, 필요시 `authProcessorFor/2`에서 **`sideChannelObservable/3`을 derived** | 기존 SatVAL 규칙에는 측면 관측 입력을 받아 결과를 만드는 가지가 있으나 Python 시나리오 코드는 관측 가능성을 계산하지 않는다. |
| S01 | `asset/2`, `componentOf/2`, `role/2`, 기본 `func/2` | 스텐실 ID는 UI에 보관. `stencil/2`는 규칙 조건에서 제거. |
| S02 | `flow/3`, `flowKind/2`, `carries/2` | 방향·끝점·내용을 분리. |
| S04 | `initialMode/2` | 시작 모드만. |
| S05 | 호출 방식이 명시된 `func/2` 값 + 실제 명령 경로·선행 TECH 결과 | 기존 그래프가 34개 TECH에 `S05`를 붙인 것은 일괄 필수조건으로 인정하지 않는다. `commandCallable/2` 제거. |
| S06·S30 | `flowProtection/3` | 각각 명령 인증·내용 암호화. 모르는 상태는 fact 없음. |
| S07 | `stores/3` 또는 `publiclyAvailable/2` | 비공개 저장 자료와 공개 출처를 구분. 공격자 보유는 derived. |
| S10·S11 | `func/2`, 저장 기록이 실제 있으면 `stores/3` | FDIR·감시·기록·이미지/테이블 갱신 기능. 기능만으로 기록 사본을 만들지 않는다. |
| S12 | `initialMode/2`, 선택적 `safeCallable/2`·`safeModeFeature/2`, 해당 `func/2` | Safe에서 허용은 Safe 전용과 다르다. [IA-0010](https://sparta.aerospace.org/technique/IA-0010/)·[EX-0011](https://sparta.aerospace.org/technique/EX-0011/)이 전제로 삼는 **실제 추가 명령·보호 차이**가 확인된 가지에서만 `safeModeFeature`를 출력한다. |
| S13 | `componentOf/2`, `role/2`, `flow/3`, `carries/2`, 조건부 `operatedBy/2` | 호스트 탑재체와 버스 경로. 물리 호스트와 운영 주체를 구분해야 하는 다중 운영자 가지에만 `operatedBy`를 추가한다. |
| S14 | `groundRole/3` | 주·예비·제공자 역할. 이용권과 다름. |
| S15 | `func(Unit,ai_model_use)`, `stores/3`, `flow/3`, `carries/2` | 모델 소비 요소와 실제 자료 흐름. 별도 `usesModel(Unit,Artifact)`는 기본 입력에서 제거. |
| S16 | `stores/3` + 조건부 `records/3` | 버스 프레임 기록의 존재와 원본 흐름을 필요할 때만 구분. |
| S17·S19 | `flow/3`, `flowKind/2`, `carries/2`, 계산된 `link/4` | 상향·하향·교차링크. 설계 화살표와 실제 접촉 구분. |
| S18 | 계산된 `link/4` | 장비 호환성은 출력 전에 검사. 대역 이름 `linkClass`·`resourceLinkClass`는 출력하지 않는다. |
| S20·S26 | `hasInterface/2`, 계산된 `physicalOpportunity/3` | 실제 센서·시험·디버그·도킹 인터페이스와 물리 기회 구분. |
| S21·S25 | `func/2`, `flow/3`, `carries/2` | 센서·PNT·시간원 기능과 입력 신호의 사용. |
| S22 | `componentOf/2`, `stores/3`, `flow/3`, `carries/2` | 협력기관 저장소·피드와 대상 임무의 연결. 저장소가 있다는 이유로 공격자 열람을 주지 않는다. |
| S23 | 처음부터 보유하면 `initialControl/2`, 나중에 얻으면 RD 통제 결과 | 열·전력·EM·시간 계측 장비. 실제 관측은 derived. |
| S27 | `flow/3`, `carries/2`, 필요하면 `flowProtection(...,bus_source_auth,State)` | 버스 수신/출처 인증. 송신원 인증 부재만으로 위조 성공을 주지 않는다. |
| S28 | `scenarioEvent/2` | 명시한 외부 사건만. 주의 분산 성공은 TECH 결과. |
| S31 | `authProcessorFor/2` | 해당 명령 흐름의 인증 자료를 측면 채널로 복원하는 가지에만. |
| S03·S08·S09·S29 | primitive 없음 | 일괄 지상 정책, 모든 요소의 CVE/버전, 가상 사용자 ACL, 이미 일어난 주의 분산을 시작 사실로 강요하지 않는다. |

## 삭제·도출로 옮긴 이전 선언

- 삭제: `stencil/2`, `dfdFlow/3`, `linkClass/2`, `resourceLinkClass/2`, `commandCallable/2`, `callableInMode/3`, `artifact/2`, `storedAt/2`, `ownedBy/2`, `artifactAbout/2`, `recordedFrom/2`, `visibility/2`, `usesModel/2`, `resourceCapability/2`, `analysisWindow/1`, `inputRoute/3`, `activeFlow/2`, `resourceReach/3`, `stationActive/3`.
- 이름·인자 변경: `dfdFlow/3` → `flow/3`; 저장 자료 묶음 → `stores/3`; 원본 흐름이 필요한 경우만 `records/3`; 실제 접촉 묶음 → `link/4`; 물리 기회 `physicalOpportunity/4` → `/3`; 사건 `scenarioEvent/2`는 창 대신 대상 ID를 받는다.
- `sideChannelObservable/3`은 **derived**. 공격자 장비 통제, 물리 관측 기회, 필요시 인증 처리 흐름을 결합한 이후에만 등장한다.

## 규칙 작성 전에 고쳐야 할 그래프 조건

1. 기존 그래프에서 `S05`가 34개 TECH의 목표 조건에 들어갔다. [전수 판정표](sparta-primitive-closure.md)에 원문 발췌와 TECH별 대체 조건을 기록했다. [EX-0012.01](https://sparta.aerospace.org/technique/EX-0012/01/)의 레지스터 변경처럼 명령 호출이 유일한 방법이 아닌 기법에서는 OR 가지로 분리한다. `S05`를 일괄 필수 primitive로 쓰지 않고 **직접 명령 가지**에서만 `func`의 구체적 동작·명령 경로·수락 결과를 연결한다. TECH 자체를 삭제하지 않는다.
2. Safe 관련 `S12`는 **Safe에서 허용**이라는 뜻만 가진다. [IA-0010](https://sparta.aerospace.org/technique/IA-0010/)·[EX-0011](https://sparta.aerospace.org/technique/EX-0011/)이 말하는 추가 명령 세트·달라진 보호 조건은 **같은 명령 처리 요소 또는 Flow**의 `safeModeFeature(Subject,Feature)`가 실제로 선택된 가지에서만 쓸 수 있다. `initialMode(safe)`나 `safeCallable`만으로는 그 차이를 만들지 않는다.
3. `A06`의 exploit 도구와 `toolTargetRole/2`, `REC-0008.03`의 알려진 결함 정보는 **그 위성에 실제로 적용되는 결함**을 증명하지 않는다. [EX-0009.03](https://sparta.aerospace.org/technique/EX-0009/03/)은 정확한 빌드와 빌드 옵션 일치를 요구한다. `R18`은 도구 준비, `R19`는 결함 지식으로만 해석한다. 해당 빌드와 결함의 일치가 선행 TECH 결과에서 확인되지 않은 exploit 성공 가지는 미충족으로 표시한다. 설계자에게 CVE를 입력하도록 요구하거나 취약점 존재를 자동 가정하지 않는다.
4. 기존 SatVAL의 [지상·궤도 접촉 계산](../satval_input_generator/contacts.py)과 [접촉 창 압축](../satval_input_generator/temporal.py)을 새 모델에서 재사용한다. C03은 DFD 흐름을 따라 계산한 **지상 Route의 `link/4`**로, C04는 기존 지상국 접촉 결과를 선택 지상국·임무·Flow ID에 매핑한 `link/4`로 출력한다. `hacl`은 새 primitive에 넣지 않는다. C05는 기존 기하 함수를 쓸 수 있지만 공격 자산별 물리 기회를 검증해야 한다. C06은 계측 장비·노출 경로를 확인해야 한다. 자세한 대응은 [C03~C06 검토표](sparta-primitive-closure.md#c03c06-기존-satval-계산과-새-모델의-접점)에 기록했다.
5. `S13`의 호스티드 탑재체가 호스트 위성의 물리 구성요소이면서 다른 운영자의 자산인 경우, `componentOf/2` 한 개로 **물리 호스트와 운영 주체**를 동시에 표현할 수 없다. [IA-0006](https://sparta.aerospace.org/technique/IA-0006/)은 두 운영자의 절차·키·일정 차이를 명시하므로, 해당 다중 운영자 가지에 `operatedBy/2`를 추가했다. 이 사실만으로 권한 이동을 만들지 않는다.

primitive의 **종류·인자·입력 경계**는 위처럼 수정했다. `safeModeFeature/2`와 `operatedBy/2`의 조건부 입력도 명시했다. [S05 TECH별 대체 조건](sparta-primitive-closure.md)은 이후 rule 작성의 입력으로 사용한다. 정확한 빌드/결함 일치와 계산되지 않은 물리·관측 조건은 확인된 사실 없이 성공 결과를 만들지 않는다. 기존 SatVAL의 시나리오 계산은 재사용하고, 기존 SatVAL 규칙을 새 규칙으로 간주하지 않는다.
