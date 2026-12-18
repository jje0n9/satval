# `static.P` predicate 재검토: 흐름·링크·모드

> **질문별 검토 기록.** 전체 말단 코드와 primitive의 최신 판정은 [SPARTA primitive 전수 검토](sparta-primitive-audit.md)를 따른다.

이 문서는 [기존 predicate 초안](sparta-static-p-predicate-contract.md)에 대한 사용자 질문을 반영한 **수정안**이다. 초안의 `linkClass`, 별도 `commandCallable`, 자료 ID별 `artifact`, `recordedFrom/2`, 창 ID가 있는 `sideChannelObservable/4`는 아래 판정으로 대체한다. 아직 `interaction_rule`을 작성하지 않는다. [MulVAL 원본 규칙](https://github.com/risksense/mulval/blob/master/kb/interaction_rules.P)처럼 입력 fact와 도출 상태를 분리하되, 시나리오의 접촉 창을 한 개씩 MulVAL 노드로 만들지 않는다. 현재 [SatVAL 시간 계산](../satval_input_generator/temporal.py)은 상세 창을 내부 기록에 두고 압축된 `linkCapable` 사실을 출력한다. 새 모델은 이 원리를 채택하되 `flow` ID를 함께 보존해 서로 다른 링크를 섞지 않는다.

| 질문한 항목 | 판정 | 이유·새 표현 |
| --- | --- | --- |
| `asset(Asset,Kind)` | 유지 | 위성·지상국 등 **그룹의 종류**가 필요하다. 예: `asset(sat_a,satellite)`, `asset(gs_a,ground_station)`. `componentOf(radio_a,sat_a)`로 소속을 연결한다. |
| `stencil(Unit,Type)` | 기본 `static.P`에서 제거 | 원본 스텐실 종류는 UI 메타데이터다. exporter가 그 종류를 `role(Unit,Role)`과 확인된 `func(Unit,Function)`으로 변환한다. 정확한 스텐실명은 UI 모델에 남긴다. |
| `dfdFlow/3` | `flow/3`으로 변경 | `flow(uplink_a,gs_tx_a,radio_a)`는 사용자가 그린 **설계상 방향 화살표**다. 공격 가능 접촉과 구분한다. |
| `linkClass/2`·`resourceLinkClass/2` | 기본 `static.P`와 기본 속성에서 제거 | [EX-0016.02](https://sparta.aerospace.org/technique/EX-0016/02/)에는 재머가 **하향 신호와 같은 주파수**로 잡음을 내야 한다고 적혀 있다. 필요한 전제는 구체적인 `vhf/uhf/s/...` 명칭 자체가 아니라 대상 신호와 공격 장비의 호환 및 수신 단말에 대한 도달 가능성이다. 주파수 등의 값이 실제 계산기에 이미 있다면 내부에서 사용하고, 성공한 접촉만 `link/4`로 출력한다. 값이 없으면 호환을 확정하지 않는다. |
| `commandCallable(Unit,Action)` | **별도 `static.P` predicate에서 제거** | [IMP-0007](https://sparta.aerospace.org/technique/IMP-0007/)은 기능의 직접 호출뿐 아니라 조건을 만들어 발동시키는 경우도 포함한다. 기존 그래프의 `S05`가 붙은 34개 TECH가 모두 명령 호출을 필수로 요구하는 것도 아니다. 예를 들어 [EX-0012.01](https://sparta.aerospace.org/technique/EX-0012/01/)의 레지스터 변경은 명령이라는 한 경로로 한정되지 않는다. 명령으로 호출 가능한 동작을 UI에서 선택했다면 그 뜻이 분명한 `func(Unit,Action)` 값으로 출력한다(예: `data_export_by_command`). 명령 수락·실행은 별도 선행 TECH의 결과로 둔다. 따라서 이 predicate를 빼도 TECH를 삭제하지 않는다. |
| `callableInMode/3` | 일반형 제거, `safeCallable(Unit,Action)`만 조건부 사용 | `initialMode(Sat,safe)`는 위성 상태일 뿐 해당 동작이 Safe에서도 허용되는지는 말하지 않는다. [IA-0010](https://sparta.aerospace.org/technique/IA-0010/)과 [EX-0011](https://sparta.aerospace.org/technique/EX-0011/)은 Safe 때 명령 집합·보호가 달라질 **수 있다**고 설명한다. `safeCallable`은 **Safe에서도 허용**된다는 뜻이며 평소에 불가능하다는 뜻이 아니다. 모든 위성에 필수 설정이 아니고 Safe에서 특정 동작을 쓰는 가지에만 요구한다. Safe 상태 자체만으로 공격 성공을 만들지 않는다. |
| `artifact/2`, `storedAt/2`, `artifactAbout/2`, `ownedBy/2` | 저장 자료의 기본 입력에서 제거하고 `stores(Store,DataKind,Subject)`로 통합 | DFD 저장소 요소가 곧 저장 위치이며 `componentOf(Store,Owner)`가 그 요소의 소속을 준다. 저장소 UI에서 자료 종류를 선택하고, 여러 위성의 자료를 담는 공용 저장소라면 `Subject`에 해당 위성·자산을 연결한다. 자료별 ID가 꼭 필요한 공격 결과가 생기기 전에는 만들지 않는다. **공개 자료의 이용 가능성**과 **공격자가 자료를 확보한 결과**는 저장소의 존재와 다르므로 별도 사실로 남긴다. |
| `recordedFrom(Artifact,Flow)` | 기본 입력에서 제거하고 필요한 경우 `records(Store,Flow,DataKind)` | `stores(db_a,command_history,sat_a)`는 대상 위성의 명령 이력이 있음을 말하지만 어느 상향 명령 흐름에서 왔는지는 말하지 않는다. 원본 신호·프레임의 출처가 후속 TECH의 호환성 조건에 영향을 줄 때만 연결한다. **재전송의 원본 Flow와 주입할 Flow가 반드시 같다는 뜻은 아니다.** DFD와 저장소 UI에서 원본 흐름 하나가 분명하면 자동 도출하고, 여럿이면 사용자에게 지정받는다. |
| `analysisWindow/1` | 제거 | 분석 기간은 시나리오 계산기의 입력과 근거 기록에 보관한다. 창마다 같은 공격 그래프 노드를 복제하지 않는다. |
| `inputRoute/3` | 기본 `static.P`에서 제거 | 직접 연결은 `flow/3`에 있다. 중간 요소를 지나는 경로는 방향·내용·전달 기능을 검증하는 **공통 경로 계산/도출**로 처리한다. 별도의 시작 가정 `inputRoute`를 사용자에게 요구하지 않는다. |
| `activeFlow/2`, `resourceReach/3` | 압축된 `link/4`로 통합 | `link(From,To,Flow,Capability)`는 계산기가 분석 기간 중 **적어도 한 번 성립한** 접촉만 출력한다. `Flow`가 실제 DFD 링크를 고정한다. Capability 값은 `rf_signal / rf_frame / optical_signal / optical_frame`처럼 매체와 호환 수준을 함께 담는다. 원본 창 목록은 그래프 밖 근거로 보관한다. |
| `stationActive/3` | 제거 | 계산기가 해당 지상국의 운용·스케줄과 RF 접촉이 함께 성립할 때만 `link(GsTx,SatRx,Flow,Quality)`를 출력한다. `groundRole(...,backup)` 자체는 활성 사실이 아니다. |
| `sideChannelObservable/4` | 창 인자를 뺀 `sideChannelObservable(Instrument,Processor,Kind)`를 **규칙에서 도출하는 상태**로 유지 | `static.P`에 직접 쓰지 않는다. 계측 자산의 능력, 대상 처리 요소의 노출, 시험 환경 접근 또는 다른 실제 관측 경로를 `static.P` 입력이나 선행 TECH 결과로 확인한 뒤 해당 경로의 규칙이 도출한다. 관측 가능은 정보 추출 성공과 별개다. |

## 설계 화살표와 계산된 링크의 차이

```prolog
asset(sat_a, satellite).
asset(gs_a, ground_station).
componentOf(radio_a, sat_a).
flow(uplink_a, gs_tx_a, radio_a).
flowKind(uplink_a, uplink).
carries(uplink_a, command).

% 시나리오 RF 계산을 통과한 경우에만 생성한다.
link(gs_tx_a, radio_a, uplink_a, rf_frame).
```

공격자 장비는 DFD에 배치하지 않는다. `resource(att_tx_a,rf_transmitter)`와 `initialControl(att_tx_a)`가 있고 계산상 대상 링크에 닿으면 `link(att_tx_a,radio_a,uplink_a,rf_frame)`을 추가할 수 있다. **장비 보유와 링크 형성 가능은 두 사실**이다. 명령 수락이나 위성 통제는 두 사실만으로 생성하지 않는다. RF 재밍은 `rf_signal` 접촉만으로 검토할 수 있어도, 유효 명령 프레임 재전송은 `rf_frame` 호환과 명령 수락 조건을 더 요구한다. 이 값으로 RF 공격이 광학 링크에 잘못 붙는 것도 막는다.

지상에서 `Entry → Gateway → Mission Service`처럼 중간 요소가 있으면 `flow/3` 여러 개를 보존한다. 경로 계산은 중간 요소의 전달 기능과 데이터 종류를 검사한다. 경로가 존재한다는 사실은 침입 성공이 아니다. 계산 결과를 규칙에서 재사용해야 한다면 한 Entry·서비스·데이터 종류에 대한 **압축 경로 상태**를 공통 helper로 만들고, 실제 지나간 화살표 목록은 UI 근거에 둔다. 이 helper의 이름·인자는 규칙 작성 단계에서 정한다.

## 창을 그래프 밖으로 옮길 때의 제한

`link/4`는 분석 기간 내 접촉이 한 번 이상 있다는 뜻이다. **서로 다른 링크가 같은 시간에 닿았다거나 A 다음 B 순서로 닿았다는 뜻은 아니다.** 그런 선후가 필수인 교차링크·재전송 분기에서만 계산기가 실제 창들을 비교한 뒤 `linkPrecedes(FirstFlow,SecondFlow)` 같은 **압축 선후 사실 하나**를 낸다. 현재 SatVAL도 상세 창은 내부 보관하고 선후·겹침을 압축해 출력한다. 창 ID를 모든 TECH predicate의 인자로 전달하지 않는다.

## Safe와 자료의 작은 반례

```prolog
func(cdh_a, data_export_by_command). % UI에서 명령으로 호출 가능한 동작으로 선택
flow(uplink_a, radio_a, cdh_a).   % 명령 흐름이 C&DH에 도달
carries(uplink_a, command).

initialMode(sat_a, safe).
func(cdh_a, safe_recovery).
safeCallable(cdh_a, safe_recovery). % 해당 복구 명령이 Safe에서도 허용될 때만
```

`func(cdh_a,data_export_by_command)`는 **호출 가능한 동작의 존재**이며 공격자가 이미 호출했다는 뜻은 아니다. 명령 흐름과 실제 수락 조건을 거쳐 선행 TECH가 실행 결과를 만들어야 한다. 마찬가지로 `initialMode`와 `func`만으로는 **Safe에서의 수락**을 단정하지 않는다. `safeCallable`은 평소에도 가능한 동작에 함께 붙을 수 있다. `safe_recovery`를 UI에서 처음부터 ‘Safe에서 허용된 복구 명령’이라고 정확히 정의하면 별도의 `safeCallable`을 생략할 수 있다.

```prolog
componentOf(db_a, gs_a).
stores(db_a, command_history, sat_a).
records(db_a, uplink_a, command_history). % 원본 흐름 일치가 필요한 분기만
```

이는 지상국 `gs_a`의 DB에 위성 `sat_a`의 `uplink_a` 이력이 있다는 뜻이다. `records`가 없으면 같은 DB에 다른 위성·링크의 명령 이력이 있어도 `uplink_a`의 이력이라고 오인할 수 있다. 다만 후속 규칙이 **위성만 맞으면 되는 명령 이력**을 요구한다면 `records`는 필요하지 않다. 재전송에 원본과 동일한 Flow ID를 요구하지도 않는다. **완전한 재전송 가능 PDU가 기록됐는지**는 `command_history`만으로 알 수 없으므로 `complete_command_pdu`처럼 구별되는 자료 종류 또는 선행 TECH의 결과가 필요하다. 공격자가 DB를 읽거나 사본을 확보했는지도 별도 결과다. [EX-0001.01](https://sparta.aerospace.org/technique/EX-0001/01/)은 완전한 명령 PDU와 운용 도구·절차 로그에서 재구성한 명령을 모두 언급한다.

## 열 측면 채널 C06의 현 상태

[EXF-0002.05](https://sparta.aerospace.org/technique/EXF-0002/05/)는 칩의 열을 센서로 계측해 정보를 추출하는 사례를 설명한다. [EX-0015](https://sparta.aerospace.org/technique/EX-0015/)는 관측 위치로 궤도상 근접, ATLO/지상 시험, 신호 경로에 이미 삽입된 장비를 구분한다. 공격 그래프에는 다음 조건부 상태를 둔다.

```prolog
sideChannelObservable(thermal_camera_a, crypto_processor_a, thermal).
```

이 상태는 **생성된 `static.P`에 직접 쓰지 않는다.** `static.P`의 계측 자산 능력·노출·초기 접근 사실 또는 선행 TECH가 얻은 접근 결과를 공격 규칙이 결합할 때 도출한다. 인증 처리 관련 가지에는 어느 프로세서가 어느 명령 흐름을 처리하는지도 필요하다. 단순한 DFD 연결·카메라 소유·RF 접촉만으로는 도출하지 않는다. 관측 가능 상태 이후 [EXF-0002.05](https://sparta.aerospace.org/technique/EXF-0002/05/)의 정보 추출을 별도 TECH 결과로 연결한다. 이 조건을 뒷받침할 UI·시나리오 입력이나 선행 TECH 결과가 없으면 해당 가지는 성립하지 않는다.

## 이번 확인으로 고정한 입력 경계

- 명령으로 호출 가능한 동작은 **요소의 설계 속성**이지만 별도 `commandCallable/2` fact로 출력하지 않는다. 실제 명령 실행은 이후 TECH의 결과다. 기존 그래프에서 `S05`가 걸린 34개 TECH는 모두 재검토 대상이며, `S05`를 일괄 필수 전제로 간주하지 않는다.
- Safe 상태에서 허용되는 동작은 **그 가지가 필요할 때만** 선택한다. `initialMode(Sat,safe)`만으로 복구·유지 명령이 허용된다고 추정하지 않는다. `safeCallable`은 Safe 전용이라는 뜻도 아니다.
- 저장 자료의 기본 입력은 `stores(Store,DataKind,Subject)`다. `artifact/2`, `storedAt/2`, `artifactAbout/2`, `ownedBy/2`, `recordedFrom/2`, `visibility(Artifact,Scope)`는 기본 `static.P`에서 삭제한다. `records/3`는 원본 흐름 구분이 실제로 필요한 경우에만 쓴다. [REC-0001](https://sparta.aerospace.org/technique/REC-0001/)의 공개 자료 경로에는 저장소와 별개인 `publiclyAvailable(Subject,DataKind)`가 필요하다. 공격자가 자료를 확보했다는 사실은 TECH의 결과다.
- `sideChannelObservable/3`은 `static.P` fact가 아니라 **설정과 접근 경로를 공격 규칙이 결합해 도출한 상태**다. 이를 도출할 노출·접근 정보가 없는 분석에서는 측면 채널 가지를 성립시킨 것으로 표시하지 않는다.

## ‘고정 화면 필드’의 뜻

이전 문서의 33개는 **사용자가 보는 속성 33개**라는 뜻이 아니었다. `flow_content`, `store_inventory` 같은 UI 입력 묶음과 `derived_rf_contact` 같은 계산 출력 묶음을 함께 센 목록이다. 용어를 **‘입력·계산 항목’**으로 고친다. 위에서 제거한 predicate는 화면 항목 자체의 삭제를 뜻하지 않는다. RF 주파수는 호환성을 실제 계산할 수 있을 때에만 계산기 입력으로 사용하며, `static.P`에는 계산을 통과한 `link/4`만 둔다.

이 수정안을 확인한 다음 나머지 predicate의 이름·인자도 같은 기준으로 정리한다. 그 전에는 SPARTA `interaction_rule`을 만들지 않는다.
