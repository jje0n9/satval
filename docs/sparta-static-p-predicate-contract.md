# SPARTA 공격 그래프용 `static.P` predicate 계약

> **이전 초안.** 전체 말단 코드와 primitive의 최신 판정은 [SPARTA primitive 전수 검토](sparta-primitive-audit.md)를 따른다. 이 파일의 선언 목록을 구현 기준으로 사용하지 않는다.

## 범위와 MulVAL 원본에서 확인한 원칙

이 문서는 [공격 흐름과 시작 입력 계약](sparta-graph-static-final.md)의 **44개 말단 입력 코드·33개 화면/계산 필드**를 MulVAL에 넘길 인자가 있는 사실로 옮긴다. 아직 SPARTA `interaction_rule`을 작성하지 않는다. 화면의 선택값과 계산 결과가 만들 수 있는 사실만 `static.P`에 쓴다.

[MulVAL 원본 `interaction_rules.P`](https://github.com/risksense/mulval/blob/master/kb/interaction_rules.P)는 입력 사실을 `primitive(...)`, 규칙 결과를 `derived(...)`, 공격 목표를 `meta(attackGoal(_))`로 선언하고 derived predicate를 table로 등록한다. 원본의 `hacl`과 `attackerLocated`는 `netAccess`를, 시스템 실행 권한과 파일 접근은 별도의 결과를 만든다. 따라서 **연결선·Entry·저장소 존재를 침해·열람·사본 보유로 바로 변환하지 않는다.** [MulVAL 3host 입력 예](https://github.com/risksense/mulval/blob/master/testcases/3host/input.P)는 `attackGoal(execCode(...))`처럼 목표 원자를 `attackGoal/1` 안에 넣는다. 여기서는 같은 형식으로 `attackGoal(impact(Target, 'IMP-0011')).`을 사용한다. 기존 MulVAL의 `hacl`, `vulExists`, `hasAccount`, `localFileProtection`은 우리 UI가 해당 포트·제품·계정·ACL을 입력하지 않으므로 기본 스키마로 복사하지 않는다.

원칙은 다음과 같다.

1. **인자 순서를 고정한다.** 첫 인자는 대체로 사실의 주체인 객체 ID, 다음은 역할·기능·종류·상태다. DFD의 표시 이름은 fact에 쓰지 않고 변경되지 않는 ID를 쓴다.
2. **종류는 별도 인자다.** `func(radio_a, data_transmit)`처럼 요소 ID와 기능 코드를 나눈다. `func(com, data_transmit)`는 `com`이라는 이름의 요소를 찾으므로 통신 역할을 뜻하지 않는다. 역할과 기능을 함께 요구할 때는 `role(Unit, com), func(Unit, data_transmit)`로 같은 `Unit`을 결합한다.
3. **최초 보유와 나중 획득을 구분한다.** 자원 설명 `resource/2`와 능력 `resourceCapability/2`는 그 물건이 무엇인지 말한다. `initialControl/1`만 처음부터 공격자가 가진다는 뜻이다. `procurementOption/2`는 조달 가능한 선택지이지 소유가 아니다. 획득은 나중의 TECH 결과로 만든다.
4. **모르는 값은 사실을 만들지 않는다.** 인증·암호화가 `미확인`이면 `used`도 `not_used`도 출력하지 않는다. 부재를 확인한 값과 입력하지 않은 값도 다르게 처리한다.
5. **계산 결과도 MulVAL 입장에서는 primitive다.** DFD·시나리오·궤도 계산기가 `static.P`를 만들기 전에 계산한 `activeFlow/2` 등은 `primitive`로 선언한다. 계산기가 없는 C03~C06의 fact는 출력하지 않는다.
6. **동적 성공 상태는 금지한다.** 공격자의 자료 사본, 지상 시스템 통제, 명령 수락, Safe 진입, IMP 달성은 `static.P`에서 선택하지 않는다. 이후 `derived` 결과로 만든다.

## 객체 ID와 공통 값

| 인자 종류 | 예 | 제약 |
| --- | --- | --- |
| `Asset`, `Unit`, `Flow`, `Artifact`, `Resource`, `Window` | `sat_a`, `radio_a`, `uplink_a`, `design_a`, `jammer_a`, `window_1` | 각 범주에서 고정 ID. 표시 이름 변경과 무관하다. 한 사실에서 같은 ID를 쓰면 같은 객체다. |
| `Role`, `Function`, `DataKind`, `Action` | `com`, `command_receive`, `status_event`, `safe_recovery` | UI 선택지의 고정 소문자 코드. 임의 텍스트를 룰 조건으로 사용하지 않는다. |
| `State` | `used`, `not_used` | `unknown`은 fact를 내보내지 않는다. |
| `Mode` | `pre_launch`, `operational`, `safe` | 위성별 시작 모드 한 개. 후속 TECH가 바꾼 모드와 구분한다. |
| `Impact` | `'IMP-0007'` … `'IMP-0014'` | 하이픈이 있으므로 Prolog atom으로 인용한다. |

## 1. 시스템 DFD와 스텐실에서 출력할 primitive

| Predicate | 각 인자의 의미 | 생성 위치와 기준 |
| --- | --- | --- |
| `asset(Asset, Kind)` | 시스템 자산 ID, `satellite / ground_station / ground_system / user_segment / partner / supplier / provider / space_environment` | DFD의 자산 그룹. 공격자 자산은 여기에 넣지 않는다. |
| `stencil(Unit, Type)` | 요소 ID, [MS-TMT 원본 스텐실](https://github.com/Hanjan-inSANE/MS-TMT-Space-Template/blob/c678dbfc34b14b46a0ca706a576df2fa0da6f36a/SPACE.tb7)의 고정 코드 | 배치한 프로세스·저장소·외부 엔터티. 원본 표시 이름을 바꿔도 Type은 유지. 주석은 룰 fact가 아니다. |
| `componentOf(Unit, Asset)` | 요소 ID, 소속 위성·지상 자산 ID | DFD 소속. 다른 위성의 요소를 섞지 않는 결합 키. |
| `role(Unit, Role)` | 요소 ID, `com / cdh / payload / pnt / store / ground_command` 등 역할 | 스텐실에서 기본 매핑. Generic Process에서만 해당 역할을 선택한다. |
| `func(Unit, Function)` | 요소 ID, 실제 기능 코드 | 스텐실의 기본 기능과 해당 요소에서 선택한 임무 기능을 같은 predicate로 출력. 기능마다 새 predicate를 만들지 않는다. |
| `dfdFlow(Flow, From, To)` | 흐름 ID, 출발 요소 ID, 도착 요소 ID | 화살표 하나가 fact 하나. 중간 요소가 있으면 각각의 화살표를 출력한다. |
| `flowKind(Flow, Kind)` | 흐름 ID, `uplink / downlink / crosslink / intra_segment / ground_to_ground / user_io / environment_signal / generic` | 원본 흐름 스텐실에서 제안하고 사용자가 선택·수정한 종류. |
| `carries(Flow, DataKind)` | 흐름 ID, 실리는 데이터 종류 | 한 선에 여러 종류면 fact 여러 줄. `command`, `status_event`, `payload_science`, `file_table`, `design_config`, `credential_key`, `bus_frame`, `pnt_time`, `user_tasking`, `ground_schedule` 등. |
| `linkClass(Flow, Class)` | RF/광 흐름 ID, `vhf / uhf / s / l / x / ka / optical` | 링크 범위가 확인된 경우에만 출력. 장비 호환을 추정하지 않는다. |
| `flowProtection(Flow, Feature, State)` | 흐름 ID, `command_auth / content_encryption / bus_source_auth`, `used / not_used` | 해당 화살표의 보호 속성. 인증과 내용 암호화는 별도 Feature 값. `미확인`은 생략. |
| `commandCallable(Unit, Action)` | 명령을 소비하는 요소 ID, 실제 명령 동작 | `func(Unit, Action)`이 있는 요소에서 사용자가 그 기능을 **명령으로 호출 가능**하다고 선택했을 때만. |
| `callableInMode(Unit, Action, Mode)` | 요소 ID, 명령 동작, `safe` | Safe에서도 호출되는 범위를 따로 선택한 경우. 모든 동작의 모드별 정책을 요구하지 않는다. |
| `artifact(Artifact, DataKind)` | 자료 ID, 설계·구성/명령 이력/키/업데이트/버스 기록/상태/탑재체/AI 모델/협력기관 피드 종류 | 저장소의 종류 체크 한 행 또는 공개 자료 목록 한 행에서 자료 ID를 생성. 이는 **존재**만 뜻한다. |
| `storedAt(Artifact, Store)` | 자료 ID, DFD 저장소 요소 ID | DB, File System, Generic Space System Data Store에 실제 배치된 경우. 공개 자료 목록만 있는 자료는 이 fact 없이 표현한다. |
| `ownedBy(Artifact, Owner)` | 자료 ID, 소유 자산·기관 ID | 파트너 자료와 임무 자료를 구분할 때 사용. 담당 개인이나 계정 목록을 요구하지 않는다. |
| `artifactAbout(Artifact, Asset)` | 자료 ID, 내용이 다루는 위성·자산 ID | 같은 DB에 여러 위성의 명령 이력이 있더라도 해당 위성 자료만 후속 TECH에 연결한다. 소유자와 **대상 위성**은 별개다. |
| `recordedFrom(Artifact, Flow)` | 기록 자료 ID, 원본 명령·버스·텔레메트리 흐름 ID | 이력·프레임 기록의 실제 생산 흐름이 확인될 때만. 다른 링크의 PDU로 바꾸지 않는다. |
| `visibility(Artifact, Scope)` | 자료 ID, `public / restricted` | 공개 자료 목록 또는 저장소 자료의 공개 범위. `public`은 열람 경로를 제공하지만 실제 수집 완료는 아니다. |
| `usesModel(Unit, Artifact)` | 모델을 소비하는 처리 요소 ID, AI 모델 자료 ID | 해당 요소가 실제 모델을 소비할 때만. 모델 종류만 체크하고 소비자를 추측하지 않는다. |
| `hasInterface(Unit, Kind)` | 대상 요소 ID, `test_debug / docking_robotic / optical_observation / electronics_exposure` | 실제 물리·시험 인터페이스가 있을 때만. RF 데이터 흐름으로 대체하지 않는다. |
| `authProcessorFor(Processor, Flow)` | 인증 처리 요소 ID, 담당 명령 흐름 ID | EXF-0002.05 같은 측면 채널 분기에서만 선택. 다른 프로세서의 열 패턴을 이 흐름의 키로 취급하지 않는다. |
| `groundRole(Station, Sat, Role)` | 지상국 요소 ID, 대상 위성 ID, `primary / backup / provider` | 임무별 주·예비·제공자 역할. 여러 위성을 지원하면 위성마다 fact를 둔다. 이용권이나 침입 권한이 아니다. |

기본 통신 기능은 예를 들어 `func(radio_a, command_receive).`, `func(radio_a, data_transmit).`로 내보낸다. 어떤 내용이 실제로 송신되는지는 그 요소에 연결된 `carries(Flow, status_event)` 또는 `carries(Flow, payload_science)`로 구분한다. `role/2`와 `func/2`는 원본 MulVAL 이름을 복사한 것이 아니라 **새 모델의 primitive 계약**이다.

### MS-TMT 35개 스텐실의 고정 코드

아래 코드가 `stencil(Unit, Type)`, `role(Unit, Role)` 또는 `flowKind(Flow, Kind)`의 **값**이다. 프로세스 이름을 사용자가 바꿔도 값은 바뀌지 않는다. 프로세스의 기본 역할은 자동 출력하지만, 기능은 통신 모듈의 합의된 `command_receive`·`data_transmit` 외에는 실제 기능 선택을 확인해 출력한다. 흐름 스텐실은 `stencil/2` 대상이 아니라 `dfdFlow/3`의 흐름 유형을 정한다.

| 원본 스텐실 | Type 또는 Kind | 자동 Role / 처리 |
| --- | --- | --- |
| Generic Space System Process | `generic_process` | `generic_process`; 기능 선택 필요 |
| Generic Space System Data Store | `generic_store` | `store` |
| Generic External Entity | `external_entity` | `external_entity` |
| Generic Space System Data Flow | `generic` | `flowKind/2` |
| Generic Trust Line Boundary | — | UI 경계, 시작 fact 없음 |
| Generic Trust Border Boundary | — | UI 경계, 시작 fact 없음 |
| Free Text Annotation | — | 주석, 시작 fact 없음 |
| OS Process | `os_process` | `os` |
| Boot Loader | `boot_loader` | `boot_loader` |
| Space Segment Attitude Control Module Process | `space_attitude` | `attitude_control` |
| Space Segment Thermal Control Module Process | `space_thermal` | `thermal_control` |
| Space Segment Communication Module Process | `space_comms` | `com`; 기본 `command_receive`, `data_transmit` |
| Space Segment Propulsion Module Process | `space_propulsion` | `propulsion` |
| Space Segment Electrical Power Module Process | `space_power` | `power` |
| Space Segment Command and Data Handling Module Process | `space_cdh` | `cdh` |
| Space Segment RPOD Module Process | `space_rpod` | `rpod` |
| Space Segment PNT Payload Module Process | `space_pnt` | `pnt` |
| Space Segment Scientific Payload Module Process | `space_payload` | `payload` |
| Ground Segment Transmission and Reception Module Process | `ground_rf` | `ground_rf` |
| Ground Segment Tracking and Ranging Module Process | `ground_tracking` | `ground_tracking` |
| Ground Segment Command Module Process | `ground_command` | `ground_command` |
| Ground Segment Payload Process Module Proces | `ground_payload_process` | `ground_payload` |
| Ground Segment Mission Analysis Module Process | `ground_mission_analysis` | `ground_analysis` |
| Ground Segment Access Terminal Module Process | `ground_access_terminal` | `ground_access` |
| User Segment Transmission and Reception Module Process | `user_rf` | `user_rf` |
| File System | `file_system` | `store` |
| Database | `database` | `store` |
| User | `user` | `user` |
| Space Environment | `space_environment` | `space_environment` |
| Intra Segment Link | `intra_segment` | `flowKind/2` |
| Crosslink Communication | `crosslink` | `flowKind/2` |
| Uplink or Downlink Communication | `uplink` 또는 `downlink` | 방향을 사용자가 확인한 `flowKind/2` |
| Ground to Ground Communication | `ground_to_ground` | `flowKind/2` |
| User IO | `user_io` | `flowKind/2` |
| Space Environment Signals | `environment_signal` | `flowKind/2` |

### 기능과 데이터 종류의 선택 코드

화면에는 한국어 문구를 표시하되 아래 값을 fact의 인자로 쓴다. 같은 값은 모든 TECH에서 재사용한다. 한 요소에 기능이 여럿이면 `func/2` fact를 여러 줄 낸다.

| UI 선택 묶음 | `func(Unit, Function)`의 Function 값 |
| --- | --- |
| 통신 모듈 기본 기능 | `command_receive`, `data_transmit` |
| 명령으로 호출할 수 있는 동작 | `data_export`, `diagnostic`, `mode_change`, `configuration_write`, `software_update`, `mission_tasking`, `bus_forward`, `time_set`, `sensor_control`, `actuator_control`, `safe_recovery` |
| 감시·기록·FDIR | `watchdog_fdir`, `status_event_log`, `bus_log`, `security_monitor` |
| 이미지·파일·테이블 적재 | `boot_image_load`, `firmware_load`, `software_package_load`, `configuration_table_load`, `payload_file_load` |
| 센서·추적·시간원 | `pnt_receive`, `time_source`, `optical_observe`, `radar_observe`, `relative_navigation`, `environment_sense`, `actuator_input` |
| AI 모델 소비 | `ai_model_use`와 `usesModel(Unit, Artifact)`를 함께 출력 |

| 흐름/자료 선택 묶음 | `carries(Flow, DataKind)` 또는 `artifact(Artifact, DataKind)`의 DataKind 값 |
| --- | --- |
| 명령·상태·탑재체 | `command`, `command_response`, `status_event`, `payload_science` |
| 파일·설계·절차 | `file_table`, `design_config`, `command_history`, `command_reference`, `update_package` |
| 보안·내부 버스 | `credential_key`, `bus_frame`, `log_record` |
| 외부 입력·모델 | `pnt_time`, `user_tasking`, `ground_schedule`, `ai_model`, `partner_feed`, `published_weakness` |

`unspecified`는 사실을 만들지 않는다. 예를 들어 저장소에 ‘설계 자료’만 확인됐으면 `design_config`를 선택하고 제품명·버전이나 안테나 배치를 더 묻지 않는다. 후속 TECH가 그 세부정보를 실제 전제로 요구할 때만 종류를 확장한다.

## 2. 공격자 가정에서 출력할 primitive

공격자는 DFD 요소가 아니다. 아래의 `Resource`는 공격자 탭에서 생성한 ID이며 DFD의 `Unit`과 다른 이름 공간을 사용한다.

| Predicate | 각 인자의 의미 | 입력/해석 |
| --- | --- | --- |
| `resource(Resource, Type)` | 공격자 자원 ID, `rf_receiver / rf_transmitter / jammer / spoofer / measurement_instrument / laser_hpm / kinetic_asset / orbital_asset / decoy / exploit_tool / payload / credential / service_right` | 처음부터 가진 자원과 조달할 수 있는 자원 모두의 **종류 설명**. 이것만으로 소유는 성립하지 않는다. |
| `resourceCapability(Resource, Capability)` | 자원 ID, `rf_receive / rf_transmit / jam / spoof / measure_rf / measure_power / measure_em / measure_thermal / direct_energy / kinetic_intercept / relay` 등 | 장비 유형에서 시스템이 자동 매핑. 예: 재머는 `jam`과 `rf_transmit`; 별도 송신기 체크를 요구하지 않는다. |
| `resourceLinkClass(Resource, Class)` | 자원 ID, 지원 RF 대역·광학 종류 | `linkClass(Flow, Class)`와 같은 Class로 결합. 미확인 대역은 호환으로 인정하지 않는다. |
| `toolTargetRole(Resource, Role)` | exploit·payload·프레임 도구 ID, 적용 대상 역할 코드 | 초기 도구를 고른 경우만. `role(Unit, Role)`와 결합한다. 이것만으로 실제 결함 존재를 단정하지 않는다. |
| `credentialScope(Resource, Service, Use)` | 자격·키 ID, 대상 서비스/명령 처리 요소 ID, `login / read / command / schedule` 등 범위 | 처음부터 유효 자격이 있다고 **명시적으로 가정**한 경우 또는 자격 자료 자체를 설명할 때. 실제 공격자 보유는 `initialControl/1` 또는 후속 결과가 결정한다. |
| `serviceRightScope(Resource, Provider, Use)` | 이용권 ID, 제공자·지상국 ID, `schedule / rf_receive / rf_transmit / data_egress / launch` | 합법적으로 사용할 수 있는 범위. 제공자 내부 시스템의 침해 권한이 아니다. |
| `initialControl(Resource)` | 자원 ID | 공격자가 시나리오 시작부터 소유·통제·사용권을 갖는 경우만. RD 등으로 나중에 얻을 자원에는 쓰지 않는다. |
| `procurementOption(Resource, Provider)` | 아직 통제하지 않는 자원 ID, 조달처 자산 ID 또는 `market` | 자원·서비스를 새로 확보할 수 있는 가지의 시작 사실. 실제 확보는 RD TECH 결과다. |

이 구조로 `initialControl(jammer_a)` **OR** `procurementOption(jammer_a, market) → RD-0005.04의 확보 결과`가 같은 `Resource` ID를 공유한다. 도구, 상업 지상국 서비스, 발사 서비스도 같은 패턴을 쓴다. `resource/2`를 공격자의 소유 사실로 읽지 않는 것이 핵심이다.

## 3. 시나리오 선택과 사전 계산 결과

| Predicate | 인자 | 출처와 제한 |
| --- | --- | --- |
| `entryPoint(Entry)` | DFD의 기존 입력 요소·흐름 ID | 공격자가 **입력을 시도할 접점**. 로그인·침해·자료 열람이 아니다. |
| `initialMode(Sat, Mode)` | 위성 ID, `pre_launch / operational / safe` | 위성별 시작 설정. 기법이 나중에 Safe로 바꾼 상태는 별도 derived 결과. |
| `analysisWindow(Window)` | 시나리오 시간 창 ID | 실제 시간·궤도·위치 값은 계산기의 입력에 보관하고, MulVAL에는 일치성 결합용 ID를 넘긴다. |
| `scenarioEvent(Event, Window)` | `space_weather / pass_transition / handover` 등, 창 ID | 해당 가지에 명시적으로 선택했을 때만. 방어자 주의 분산은 시작 사건으로 넣지 않는다. |
| `attackGoal(impact(Target, Impact))` | DFD 목표 요소 ID, IMP ID | MulVAL의 **meta 목표 질의**. `impact/2`가 이미 달성됐다는 사실이 아니다. |
| `inputRoute(From, To, DataKind)` | Entry/중간/대상 요소 ID, 전달 가능한 내용 종류 | C03 계산기. 방향 있는 DFD 경로를 중간 요소까지 탐색하고, 전송·전달 기능과 내용이 맞을 때만 출력. 침해·접속 권한은 아니다. **현재 생성기 미구현.** |
| `activeFlow(Flow, Window)` | RF 상향·하향·교차링크 흐름 ID, 실제 접촉 창 ID | C01/C02 계산기. 그려진 설계 링크와 같은 시점 접촉을 모두 확인. 기존 RF/ISL 생산자를 새 스키마에 맞춰 연결해야 한다. |
| `resourceReach(Resource, Flow, Window)` | 공격자 장비 ID, 대상 RF/광 흐름 ID, 실제 창 ID | C01의 공격자 장비 호환·접촉. `initialControl` 또는 후속 획득과는 별개. |
| `stationActive(Station, Sat, Window)` | 지상국 ID, 위성 ID, 시간 창 ID | C04 계산기. `groundRole(..., backup)`만으로 활성화하지 않는다. **현재 생성기 미구현.** |
| `physicalOpportunity(Resource, Target, Kind, Window)` | 공격 자산 ID, 대상 요소/위성 ID, `laser_exposure / proximity / docking / intercept` 등, 창 ID | C05 거리·시선·지향 계산. RF 접촉으로 대체하지 않는다. **현재 생성기 미구현.** |
| `sideChannelObservable(Instrument, Processor, Kind, Window)` | 계측 자산 ID, 인증 처리 요소 ID, `thermal / power / em / timing`, 창 ID | C06 관측 위치·노출 경로 계산. `authProcessorFor(Processor, Flow)`와 별도로 결합. **현재 생성기 미구현.** |

`attackGoal/1`은 MulVAL 원본처럼 rule 파일에서 `meta(attackGoal(_)).`로 선언한다. 나머지 위 표의 사실은 모두 `primitive` 선언 대상이다. 후속 `interaction_rule`에서 만들 상태는 **동일한 predicate 이름을 primitive로 중복 선언하지 않는다.**

### MulVAL 선언 형식

다음 선언은 나중에 만들 **규칙 파일의 헤더**에 들어간다. `static.P`에는 `primitive(...)` 선언이 아니라 인자가 실제 값으로 채워진 ground fact를 쓴다.

```prolog
primitive(asset(_asset, _kind)).
primitive(stencil(_unit, _type)).
primitive(componentOf(_unit, _asset)).
primitive(role(_unit, _role)).
primitive(func(_unit, _function)).
primitive(dfdFlow(_flow, _from, _to)).
primitive(flowKind(_flow, _kind)).
primitive(carries(_flow, _dataKind)).
primitive(linkClass(_flow, _class)).
primitive(flowProtection(_flow, _feature, _state)).
primitive(commandCallable(_unit, _action)).
primitive(callableInMode(_unit, _action, _mode)).
primitive(artifact(_artifact, _dataKind)).
primitive(storedAt(_artifact, _store)).
primitive(ownedBy(_artifact, _owner)).
primitive(artifactAbout(_artifact, _asset)).
primitive(recordedFrom(_artifact, _flow)).
primitive(visibility(_artifact, _scope)).
primitive(usesModel(_unit, _artifact)).
primitive(hasInterface(_unit, _kind)).
primitive(authProcessorFor(_processor, _flow)).
primitive(groundRole(_station, _sat, _role)).

primitive(resource(_resource, _type)).
primitive(resourceCapability(_resource, _capability)).
primitive(resourceLinkClass(_resource, _class)).
primitive(toolTargetRole(_resource, _role)).
primitive(credentialScope(_resource, _service, _use)).
primitive(serviceRightScope(_resource, _provider, _use)).
primitive(initialControl(_resource)).
primitive(procurementOption(_resource, _provider)).

primitive(entryPoint(_entry)).
primitive(initialMode(_sat, _mode)).
primitive(analysisWindow(_window)).
primitive(scenarioEvent(_event, _window)).
meta(attackGoal(_goal)).

primitive(inputRoute(_from, _to, _dataKind)).
primitive(activeFlow(_flow, _window)).
primitive(resourceReach(_resource, _flow, _window)).
primitive(stationActive(_station, _sat, _window)).
primitive(physicalOpportunity(_resource, _target, _kind, _window)).
primitive(sideChannelObservable(_instrument, _processor, _kind, _window)).
```

## 4. 33개 화면·계산 필드와 predicate 매핑

| 고정 화면 필드 | 출력 predicate | 처리 |
| --- | --- | --- |
| `node_identity` | `asset/2`, `stencil/2`, `componentOf/2`, `role/2`, 기본 `func/2` | 원본 스텐실 코드에서 자동 매핑. |
| `flow_topology` | `dfdFlow/3`, `flowKind/2` | 화살표 ID와 방향 유지. |
| `flow_content` | `carries/2` | 복수 선택은 여러 fact. |
| `command_auth` | `flowProtection/3` | Feature=`command_auth`. |
| `content_encryption` | `flowProtection/3` | Feature=`content_encryption`. |
| `bus_integrity` | `flowProtection/3` | Feature=`bus_source_auth`. |
| `rf_link_class` | `linkClass/2`, `resourceLinkClass/2` | 선택한 대상이 흐름인지 공격 장비인지 구분. |
| `store_inventory` | `artifact/2`, `storedAt/2`, `ownedBy/2`, `artifactAbout/2`, 기록이면 `recordedFrom/2`, `visibility/2` | 자료 종류별 생성 ID. 관련 위성·원본 흐름은 기존 DFD ID에서 선택. |
| `process_action` | `func/2`, 선택 시 `commandCallable/2` | 기능 존재와 명령 호출을 분리. |
| `safe_action` | `callableInMode/3` | Safe에서 호출되는 실제 Action만. |
| `monitor_log_fdir` | `func/2`, 실제 저장 기록이 있으면 `artifact/2`, `storedAt/2`, `recordedFrom/2` | 로그 기능과 기록 사본 보유를 구분. |
| `update_load` | `func/2`, 명령 호출 가능하면 `commandCallable/2` | 이미지/테이블 적재 종류는 Function 값. |
| `payload_host_relation` | `componentOf/2`, `dfdFlow/3` | 탑재체 소속과 실제 게이트웨이 흐름. |
| `ground_mission_role` | `groundRole/3` | 위성별 역할. |
| `sensor_function` | `func/2`, 입력 신호가 있으면 `carries/2` | 소비 기능과 데이터 경로 모두 확인. |
| `ai_model_use` | `usesModel/2`, `artifact/2` | 모델 소비자와 자료 ID를 결합. |
| `physical_interface` | `hasInterface/2` | 실제 있는 인터페이스만. |
| `auth_processor_flow` | `authProcessorFor/2` | 측면 채널 분기에서만. |
| `satellite_start_mode` | `initialMode/2` | 위성마다 한 값. |
| `public_artifact` | `artifact/2`, `ownedBy/2`, `artifactAbout/2`, `visibility/2` | 공개 자료 목록. 관련 대상은 기존 자산 ID에서 선택. 실제 수집 완료는 derived. |
| `attacker_equipment` | `resource/2`, `resourceCapability/2`, `resourceLinkClass/2`, `initialControl/1` | 장비 유형에서 능력 자동 매핑. |
| `attacker_initial_tool` | `resource/2`, `toolTargetRole/2`, `initialControl/1` | 이미 보유한 도구만. |
| `attacker_initial_credential` | `resource/2`, `credentialScope/3`, `initialControl/1` | 실제 사용 범위 명시. |
| `attacker_procurement` | `resource/2`, `resourceCapability/2`, `procurementOption/2` | 조달 가능과 이미 보유를 구분. |
| `attacker_initial_service_right` | `resource/2`, `serviceRightScope/3`, `initialControl/1` | 대여·계약 이용권의 범위. |
| `scenario_focus` | `entryPoint/1`, `attackGoal/1` | 목표 요소는 목표 원자 안에 포함. |
| `scenario_window` | `analysisWindow/1` | 시간·궤도 원자료는 계산기 입력. |
| `scenario_external_event` | `scenarioEvent/2` | 선택한 사건만. |
| `derived_ground_path` | `inputRoute/3` | C03 출력. |
| `derived_rf_contact` | `activeFlow/2`, `resourceReach/3` | C01/C02 출력. |
| `derived_ground_active` | `stationActive/3` | C04 출력. |
| `derived_physical_opportunity` | `physicalOpportunity/4` | C05 출력. |
| `derived_side_channel` | `sideChannelObservable/4` | C06 출력. |

## 5. 시작 코드 44개의 재사용 위치

아래는 **코드 하나마다 새 predicate를 만들지 않았는지** 확인하는 색인이다. 괄호 속 값은 독립 predicate가 아니라 두 번째·세 번째 인자의 고정 선택 코드다.

| 말단 코드 | 읽을 primitive |
| --- | --- |
| S01 | `asset/2`, `stencil/2`, `componentOf/2`, `role/2`, `func/2` |
| S02 | `dfdFlow/3`, `flowKind/2`, `carries/2`; 계산 시 `inputRoute/3` |
| S04 | `initialMode/2` |
| S05 | `func/2`, `commandCallable/2` |
| S06 | `flowProtection(Flow, command_auth, State)` |
| S07 | `artifact/2`, `storedAt/2`, `ownedBy/2`, `artifactAbout/2`, `visibility/2` |
| S10 | `func/2`, `artifact/2`, `storedAt/2`, `recordedFrom/2` |
| S11 | `func/2`, `commandCallable/2` |
| S12 | `callableInMode(Unit, Action, safe)` |
| S13 | `componentOf/2`, `dfdFlow/3` |
| S14 | `groundRole/3` |
| S15 | `usesModel/2`, `artifact/2` |
| S16 | `artifact/2`, `storedAt/2`, `recordedFrom/2`, `carries/2` |
| S17 | `flowKind/2`, `carries/2`, `activeFlow/2` |
| S18 | `linkClass/2`, `resourceLinkClass/2`, `resourceReach/3` |
| S19 | `dfdFlow/3`, `flowKind(Flow, crosslink)`, `activeFlow/2` |
| S20 | `hasInterface/2`, `physicalOpportunity/4` |
| S21 | `func/2`, `carries/2` |
| S22 | `artifact/2`, `ownedBy/2`, `artifactAbout/2`, `storedAt/2`, `carries/2` |
| S23 | `resource/2`, `resourceCapability/2`, `sideChannelObservable/4` |
| S25 | `func/2`, `carries/2` |
| S26 | `hasInterface/2` |
| S27 | `dfdFlow/3`, `carries/2`, `flowProtection(Flow, bus_source_auth, State)` |
| S28 | `scenarioEvent/2` |
| S30 | `flowProtection(Flow, content_encryption, State)` |
| S31 | `authProcessorFor/2` |
| A01 | `entryPoint/1`, `attackGoal/1` |
| A02·A03 | `resource/2`, `resourceCapability/2`, `resourceLinkClass/2`, `initialControl/1` |
| A04·A05 | `resource(Resource, jammer/spoofer)`, `resourceCapability/2`, `initialControl/1` |
| A06 | `resource/2`, `toolTargetRole/2`, `initialControl/1` |
| A07·A08·A09 | `resource/2`, `resourceCapability/2`, `initialControl/1` |
| A10 | `serviceRightScope/3`, `initialControl/1` 또는 `procurementOption/2` |
| A11 | `credentialScope/3`, `initialControl/1` |
| A12 | `resource/2`, `procurementOption/2` |
| C01 | `activeFlow/2`, `resourceReach/3` |
| C02 | `activeFlow(Flow, Window)` 및 `flowKind(Flow, crosslink)` |
| C03 | `inputRoute/3` |
| C04 | `stationActive/3` |
| C05 | `physicalOpportunity/4` |
| C06 | `sideChannelObservable/4` |

기존 S03(모든 지상 접근 정책), S08(전 요소 제품·버전/CVE), S09(사람별 ACL), S29(이미 일어난 방어자 분산)는 기본 입력에서 제거한 상태를 유지한다.

## 6. 입력과 결합의 작은 예

사용자가 위성 A에 통신 모듈 `radio_a`, C&DH `cdh_a`, 지상 명령 요소 `command_gs_a`를 놓고 하나의 상향 화살표 `uplink_a`를 그린 경우다. 아래는 **입력 모양의 예시**이며 공격 성공 사실은 없다.

```prolog
asset(sat_a, satellite).
asset(gs_a, ground_station).
stencil(radio_a, space_comms).
componentOf(radio_a, sat_a).
role(radio_a, com).
func(radio_a, command_receive).
func(radio_a, data_transmit).
componentOf(cdh_a, sat_a).
stencil(command_gs_a, ground_command).
componentOf(command_gs_a, gs_a).
dfdFlow(uplink_a, command_gs_a, radio_a).
flowKind(uplink_a, uplink).
carries(uplink_a, command).
flowProtection(uplink_a, command_auth, used).
commandCallable(cdh_a, safe_recovery).
callableInMode(cdh_a, safe_recovery, safe).
initialMode(sat_a, operational).
entryPoint(command_gs_a).
analysisWindow(window_1).
attackGoal(impact(cdh_a, 'IMP-0007')).
```

이때 `role(Unit, com), func(Unit, command_receive), componentOf(Unit, Sat)`는 **같은** `radio_a`와 `sat_a`로 결합된다. `flowProtection(..., used)`는 인증이 있다는 설정일 뿐 공격자가 키를 갖고 있다는 뜻이 아니다. `initialMode(sat_a, operational)`이어도 후속 플러딩 결과로 같은 위성이 Safe에 들어갈 가능성은 별도 derived 상태로 표현한다.

같은 지상 DB에 여러 위성의 자료가 저장될 수 있으므로 자료의 소유자와 대상 위성도 분리한다.

```prolog
stencil(history_db, database).
componentOf(history_db, gs_a).
artifact(command_history_a, command_history).
storedAt(command_history_a, history_db).
ownedBy(command_history_a, gs_a).
artifactAbout(command_history_a, sat_a).
recordedFrom(command_history_a, uplink_a).
visibility(command_history_a, restricted).
```

이 사실들은 `sat_a`의 명령 이력이 DB에 **있다**는 뜻이다. 공격자가 그 DB를 읽거나 이력을 확보했다는 fact는 아니다.

공격자 재머의 경우에는 다음처럼 초기 보유와 조달 경로를 **서로 다른 시나리오 가지**로 낸다. 한 시나리오에 두 가지를 모두 넣어 RD 획득을 중복하지 않는다.

```prolog
% 초기 보유 가지
resource(jammer_a, jammer).
resourceCapability(jammer_a, jam).
resourceCapability(jammer_a, rf_transmit).
resourceLinkClass(jammer_a, x).
initialControl(jammer_a).

% 별도의 조달 가지에서는 위 initialControl을 빼고 다음 사실을 쓴다.
% procurementOption(jammer_a, market).
```

## 다음 검증 기준

각 predicate는 (1) 위 33개 필드 중 실제 생산자, (2) 인자별 객체 유형과 같은 대상 결합, (3) `static.P`인지 후속 derived인지, (4) 모르는 값의 처리, (5) 해당 IMP 경로에서 읽을 곳이 있어야 한다. 이 계약이 승인·구현되면 `primitive` 선언, 계산기 C03~C06, 공통 중간 상태, 마지막으로 SPARTA `interaction_rule` 순으로 작성한다. 원문 근거 H/M/L은 [공격 흐름 엑셀](../outputs/01a230a3-292e-7120-9d10-c47b92441870/SPARTA%20공격%20흐름과%20static.P%20확정%20검토%20(자료%20범위%20추가).xlsx)의 TECH 연결 행에 유지한다.
