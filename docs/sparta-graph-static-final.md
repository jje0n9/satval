# SPARTA 공격 흐름과 static.P 시작 입력 확정 계약

> **2026-12-05 실행 상태 갱신:** 아래 C03~C06의 `pending` 표기는 그래프 설계 당시의 기록이다. 현재 primitive 선언·생성기의 44개 말단 생산 가능 여부는 [primitive 전체 말단 재검토](sparta-primitive-readiness.md)를 우선 적용한다. 이 문서의 경로는 여전히 조건부 도식이며 실행된 MulVAL 규칙은 아니다.

> **말단 조건 갱신:** 이 문서와 동반 엑셀의 S05·exploit·C03~C06 조건은 [primitive 말단 폐쇄 검토](sparta-primitive-closure.md)의 TECH별 판정과 생산 가능성 표를 우선 적용한다. 기존 1,255개 경로는 조건부 도식이며 수정된 predicate로 실행 검증된 규칙이 아니다.

## 판정 대상과 확정 범위

[SPARTA 공식 기법 설명](https://sparta.aerospace.org/technique/SPARTA)의 현지 보관본 220개 활성 기법과 이전의 전제·결과 상세, IMP 그래프를 다시 대조했다. 폐기 기법은 제외했다. 설계용 연결은 8개 IMP 목표에서 역방향으로 추적하고, 결과가 후속 전제와 **같은 대상·자료·권한·시점**을 가리키는 경우에만 연결했다. 근거 문구와 판정은 [동반 엑셀](../outputs/01a230a3-292e-7120-9d10-c47b92441870/SPARTA%20공격%20흐름과%20static.P%20확정%20검토%20(자료%20범위%20추가).xlsx)에 행별로 보존했다.

- 활성 기법 220개 = 표시된 IMP 경로의 구체 기법 136개 + 선택적·대안적 준비 기법 45개 + 분류용 상위 기법 31개 + IMP 목표 8개. **45개를 무의미한 기법으로 버리지 않는다.** 결과가 실제로 필요한 분기에서만 OR·보조 경로로 쓴다.
- 결과를 구분한 직접 IMP 연결 138개를 포함해 선택 관계 312개를 검토했다. 근거가 성립하지 않는 직접 효과 1개(`PER-0005 → IMP-0011`)를 제거하고, 관측을 필수 전제로 강제하던 `REC-0007 → IA-0010`은 선택적 시점 정보로 옮겼다.
- 원래 표시 경로와 새 분기 1,255행 중 9행을 근거 부족으로 제외하고 1,246행을 **조건부 설계 경로**로 유지했다. 동일한 TECH/연결 조합을 합치면 1,238개다. 별도 열거 검증에서 누락 0개, 초과 0개였다. 이는 유한 TECH 연결과 명시된 두 AND 결합의 검사이며, 공통 조건의 모든 OR 조합·실제 DFD 인스턴스·공격 성공을 증명하지 않는다.
- H/M/L은 원문에 의해 해당 **연결을 룰 후보로 쓰는 확신도**다. H도 특정 위성의 성공 보증이 아니다. 저장소의 존재, 열람 가능, 실제 사본 확보; 지상 경로 도달, 지상 시스템 침해, 명령 송신 권한; Safe 상태와 그 관측을 서로 다른 상태로 유지한다.

## 공격 그래프 작성 규칙

1. IMP가 요구하는 직접 효과를 고르고 그 효과를 만든 TECH 결과를 연결한다. 동일 TECH의 여러 결과는 별도 연결 ID로 둔다. `A OR B`는 별도 가지, `A AND B`는 결합 노드로 기록한다.
2. 각 선행 TECH의 결과가 후속 조건의 대상 위성·서비스·자료·권한 범위와 일치해야 한다. `RD` 장비 획득과 공격자의 초기 보유는 **OR**이고, 획득 TECH의 전제로 초기 보유를 요구하지 않는다.
3. 더 내려갈 선행 TECH가 없으면 말단을 DFD, 그 요소의 선택식 속성, 공격자 초기 가정, 시나리오 선택, 계산 결과 중 하나에 매핑한다. 이 다섯 출처로 만들 수 없는 성공 상태는 `static.P`에 쓰지 않고 미해결로 표시한다.
4. 분류용 상위 기법은 실제 실행 단계로 끼워 넣지 않는다. 선택적 준비 기법은 해당 결과가 쓰이는 분기에서만 연결한다. 원문이 'may/could'라고 할 때는 필수 선행으로 강제하지 않는다.
5. UI에서 `미확인`을 고르면 성공·실패 어느 쪽 fact도 내보내지 않는다. 기법 결과는 규칙이 생성하며 사용자가 시작 설정에서 성공으로 체크하지 않는다.
6. 지상·협력기관·공급자·시험 환경의 시작 TECH는 Entry와 방향 경로만으로 침해 결과를 만들지 않는다. 원문에 나온 해당 경로의 **도구/악성 입력, 유효 자격, 운영자 상대 입력** 중 성립하는 한 가지를 기법의 시도 방식으로 붙인다. `static.P`에는 그 방법에 필요한 초기 도구·자격 또는 입력 흐름만 두며, 피싱 성공·시스템 침해는 TECH의 조건부 결과다. 19개 시작 TECH의 전체 OR는 엑셀 `시작 TECH` 시트에 기록했다.

### 수정한 연결의 대표 예

| 앞 상태·TECH | 뒤 상태·TECH | 연결 이유 | 판정 |
| --- | --- | --- | --- |
| `EX-0013`에서 실제 Safe 보호 모드 진입 | `IA-0010`의 Safe 시점 최초 실행 | [EX-0013 원문](https://sparta.aerospace.org/technique/EX-0013/)은 누적 상태로 보호 모드에 들어갈 수 있다고 기술하고, [IA-0010 원문](https://sparta.aerospace.org/technique/IA-0010/)은 Safe 상태 시점의 실행을 기술한다. 플러딩만으로 Safe 진입을 단정하지 않는다. | M, 결과 발생 시 |
| `REC-0007`의 Safe 징후 관측 | `IA-0010`의 시점 선택 | [REC-0007 원문](https://sparta.aerospace.org/technique/REC-0007/)은 후속 행동의 시점 선택에 도움이 된다고 한다. 관측은 Safe 상태의 원인이 아니다. | M, 선택적 보조 |
| `PER-0005`의 지속 유효 자격 | 같은 지상 시스템의 후속 명령 TECH | [PER-0005 원문](https://sparta.aerospace.org/technique/PER-0005/)은 자격을 이용한 지속 접근과 후속 명령 실행을 구분한다. 명령 권한이 실제로 포함될 때만 연결한다. | M, 선택적 보조 |
| `EXF-0002.05`의 관측 | `DE-0004`의 인증 재료 사용 | [EXF-0002.05 원문](https://sparta.aerospace.org/technique/EXF-0002/05/)의 열 패턴 자체는 키가 아니다. 같은 명령 흐름의 유효한 인증 재료를 실제 복구한 결과가 있을 때만 [DE-0004](https://sparta.aerospace.org/technique/DE-0004/)로 간다. | L, 엄격한 조건부 |

### 시작 설정에서 IMP까지의 예시

- **P0859, H:** 공격자 가정의 재머 조달 경로(`A12`) → [RD-0005.04](https://sparta.aerospace.org/technique/RD-0005/04/)에서 **해당 링크 대역의 재머 확보** → DFD의 하향 데이터 흐름(`S17`)과 같은 시간 창의 RF 접촉(`C01`) → [EX-0016.02](https://sparta.aerospace.org/technique/EX-0016/02/) 하향 재밍 → 실제 하향 데이터 전달 방해 → [IMP-0011](https://sparta.aerospace.org/technique/IMP-0011/). 재머 선택이 송신 능력을 포함하므로 일반 송신기를 추가로 요구하지 않는다. [연결 E249·E060의 원문](../tmp/sparta-xlsx-review-20261202/graph-static-contract-v3.json)을 확인한다.
- **P0271, L:** 공격자 가정의 RF 장비 조달 경로(`A12`) → [RD-0001.01](https://sparta.aerospace.org/technique/RD-0001/01/) 장비 확보 → 실제 RF 접촉(`C01`)과 호환 범위(`S18`) → [IA-0008.01](https://sparta.aerospace.org/technique/IA-0008/01/) 공격자 지상국 → [EX-0013](https://sparta.aerospace.org/technique/EX-0013/) 플러딩이 **실제로 같은 위성을 Safe 상태에 넣은 분기만** → [IA-0010](https://sparta.aerospace.org/technique/IA-0010/) → Safe에서 호출 가능한 복구 동작(`S12`)과 실제 명령 가능 결과(`R04`) → [EX-0011](https://sparta.aerospace.org/technique/EX-0011/) → [EX-0012.07](https://sparta.aerospace.org/technique/EX-0012/07/) → [IMP-0008](https://sparta.aerospace.org/technique/IMP-0008/). 각 효과와 권한이 모두 같은 위성·창에서 성립해야 하므로 L이다.

## 최종 static.P 입력의 출처

`static.P`는 **시나리오 시작 전에 확정 가능한 사실**을 담는다. DFD에 공격자 스텐실을 놓지 않는다. DFD의 Entry는 시도할 수 있는 접점이고, 지상 서비스 권한·명령 수락·자료 확보는 선행 TECH의 결과다. 원본 [MS-TMT Space Template의 35개 스텐실](https://github.com/Hanjan-inSANE/MS-TMT-Space-Template/blob/c678dbfc34b14b46a0ca706a576df2fa0da6f36a/SPACE.tb7)을 그대로 쓴다. 위성 소속 그룹과 공격자 탭은 새 스텐실이 아니다.

| 출처 | 확정할 입력 | 생성하면 안 되는 상태 |
| --- | --- | --- |
| 시스템 DFD | 프로세스·저장소와 소속, 단일 방향 화살표, 화살표의 내용 유형, 저장 데이터 종류 | 그려졌다는 이유만으로 침해·열람·명령 권한 |
| 요소/흐름 속성 | 실제로 있는 명령 동작·센서·로그·업데이트·버스 수신 기능, 명령 인증·내용 암호화 | 취약점 적용·인증 우회·명령 수락 |
| 위성별 시나리오 속성 | `pre_launch / operational / safe` 중 시작 모드 | Safe 전환 TECH를 이미 수행한 사실 |
| 공격자 가정 탭 | 초기 장비·도구·키·자격·서비스 이용권과 별도 조달 가능 경로, 각각의 대상 범위 | RD/REC/EXF를 통한 미래 획득을 초기 소유로 중복 |
| 시나리오 탭 | Entry, 목표 요소, IMP 목표, 시간·궤도·위치·외부 사건 | Entry 선택을 지상 시스템 침해 성공으로 해석 |
| 계산 결과 | 방향이 맞는 지상 전달 경로, 같은 창의 RF·교차링크 접촉, 활성 지상국, 물리 접근, 측면 관측 | 설계상 링크를 실제 접촉 또는 명령 수락으로 해석 |

### 44개 시작 입력 코드의 최종 처리

| 코드 | 시작에 필요한 사실 | UI·계산 출처 | 판정 |
| --- | --- | --- | --- |
| A01 | Entry·공격 대상·IMP 목표 | 시나리오에서 기존 DFD ID와 목표 기법 ID 선택 | keep |
| A02 | 공격자 초기 RF 수신기 | 공격자 탭에서 수신 장비와 지원 링크 선택 | keep |
| A03 | 공격자 초기 RF 송신기 | 공격자 탭에서 송신 장비와 지원 링크 선택 | keep |
| A04 | 공격자 재머 | 공격자 탭에서 장비 유형 `재머` 선택. 별도 재밍 능력 체크 없음 | merge |
| A05 | 공격자 PNT·제어 신호 스푸퍼 | 공격자 탭에서 장비 유형 `스푸퍼` 선택. 별도 능력 체크 없음 | merge |
| A06 | 공격자 초기 exploit·payload | 처음부터 가진 경우만 도구 유형·대상 범위 선택. RD로 획득하면 초기값에서 제외 | conditional |
| A07 | 공격자 레이저·고출력 EM 자산 | 공격자 탭에서 자산 유형·초기 통제·배치 선택 | keep |
| A08 | 공격자 운동에너지 자산 | 공격자 탭에서 자산 유형·초기 통제·배치 선택 | keep |
| A09 | 공격자 초기 궤도·근접·기만 자산 | 공격자 탭에서 자산 유형·위치·초기 통제 선택 | keep |
| A10 | 지상국·발사 서비스 | **계약할 능력**과 **이미 가진 이용권**을 분리. 이용권을 RD에서 얻으면 초기값 아님 | split |
| A11 | 초기 자격·키 | 공격자 탭에서 명시적으로 가정한 것만 대상 서비스·권한 범위 선택 | conditional |
| C01 | RF 접촉 기회 | DFD 상향·하향 흐름 + 시간·궤도 접촉 계산. 광학은 별도 검증 필요 | conditional |
| C02 | 교차링크 접촉 기회 | DFD 교차링크 + 같은 시점의 두 위성 접촉 계산 | conditional |
| C03 | 지상 경로 도달성 | Entry부터 지상 DFD 흐름의 방향·내용·전달 기능을 계산해 Route ID의 `link/4`와 `carries/2`로 압축. `hacl` 미사용 | preprocessing mapping pending |
| C04 | 예비 지상국 활성 시간 | 기존 SatVAL의 지상국↔위성 접촉 창 계산을 재사용하고 선택·운용 지상국, 임무, DFD Flow ID의 `link/4`로 결합. 별도 운용 일정은 현재 없음 | contact exists; mapping pending |
| C05 | 레이저 조사·접근·충돌 기회 | 기존 궤도 위치·거리·시선 함수를 재사용하되 자산별 물리 효과를 추가 검증. RF 데이터 흐름으로 대체 불가 | geometry exists; effect checks pending |
| C06 | 인증 처리 요소의 열·전력·EM 관측 | 기존 SatVAL 규칙은 관측 입력을 가정. Python 시나리오 코드는 장비 위치·노출 경로·동일 처리 요소를 계산하지 않음 | observation calculation pending |
| S01 | 실제 프로세스와 소속 위성·지상 시스템 | DFD에서 해당 원본 프로세스 스텐실 배치 | keep |
| S02 | 프로세스 간 방향 있는 데이터 흐름 | DFD 화살표의 시작·끝과 흐름 유형·내용 | keep |
| S04 | 위성의 시작 운용 모드 | 위성별 `pre_launch / operational / safe` | keep |
| S05 | 명령으로 호출되는 실제 기능 | 34개 목표 조건과 36개 연결 조건에서 일괄 필수로 두던 방식은 폐기. 실제 명령 가지에서 `func/2`와 명령 제출 경로를 결합하는 [TECH별 재검토](sparta-primitive-closure.md) 적용 | superseded |
| S06 | 명령 흐름의 인증 | 해당 데이터 흐름에서 사용·미사용·미확인 | keep |
| S07 | 설계 문서·명령 이력 등 자료의 존재 | DB·파일시스템의 데이터 종류·소유 조직·공개 범위. 공개 웹 자료는 별도 자료 목록 | keep |
| S10 | 감시·FDIR·로그 기능과 저장 기록 | 해당 C&DH·OS·저장소에서 기능·기록 종류 선택 | keep |
| S11 | 이미지·파일·테이블 갱신 기능 | 해당 Boot Loader·OS·C&DH의 실제 적재 동작 선택 | keep |
| S12 | Safe에서 호출되는 복구 명령 | C&DH에 실제 복구 명령이 있고 해당 가지가 쓰일 때만 선택 | keep |
| S13 | 호스티드 탑재체와 버스 게이트웨이 | 탑재체·호스트 소속 및 그 사이의 실제 데이터 흐름 | keep |
| S14 | 임무 지상국의 주·예비·제공자 역할 | 지상 통신·명령 요소의 임무 ID와 역할 | keep |
| S15 | AI 모델의 실제 사용 | 모델을 소비하는 OS·C&DH·탑재체 기능과 입력 흐름 | keep |
| S16 | 버스 프레임의 기록 | 버스 로거와 저장소의 데이터 종류, 유입 흐름 | keep |
| S17 | 상향·하향·교차링크와 내용 | 통신 데이터 흐름의 유형·내용. 시간별 접촉은 별도 계산 | keep |
| S18 | 공격 장비와 대상 링크의 호환 범위 | 공격자 탭 장비 유형·지원 링크 범위. 필요하면 대역 선택 | keep |
| S19 | 위성 간 교차링크 | `Crosslink Communication` 화살표의 두 위성·내용·필요한 보호 설정 | keep |
| S20 | 물리 접촉·관측 대상 인터페이스 | 해당 RPOD·센서·탑재체의 실제 기능과 물리 기하 계산 | conditional |
| S21 | 센서·추적·액추에이터의 값 소비 | 해당 PNT·탑재체·자세제어 요소의 기능 및 유입 데이터 흐름 | keep |
| S22 | 협력기관 자료나 TT&C 피드 | 해당 DB·파일시스템의 데이터 종류·소유자와 임무로 가는 흐름 | keep |
| S23 | 공격자의 계측 장비 | 공격자 탭의 RF·전력·EM·열·정밀시간 장비 유형 | keep |
| S25 | PNT 수신과 시간원 | PNT·추적 요소의 기능과 입력 신호 흐름 | keep |
| S26 | 시험·디버그·도킹 인터페이스 | 실제 Boot Loader·OS·RPOD에 있을 때만 기능 선택 | conditional |
| S27 | 버스 메시지를 받는 요소와 보호 | `Intra Segment Link`의 송신·수신 요소, 내용, 필요할 때 인증 | conditional |
| S28 | 우주기상·패스·전환 등 외부 사건 | 이를 명시한 가지에서만 시나리오 사건 선택 | conditional |
| S30 | 흐름 내용의 암호화 | 해당 데이터 흐름의 사용·미사용·미확인 | keep |
| S31 | 인증 처리 요소가 담당하는 명령 흐름 | 열 측면 채널 가지에서만 실제 프로세서와 명령 흐름 연결 | conditional |
| A12 | 공격 자원·서비스를 새로 조달할 수 있는 경로 | 공격자 가정 탭의 조달 유형. 초기 소유와 구분 | 추가 |

`S03` 일괄 지상 접근 정책, `S08` 모든 요소의 제품·버전/CVE, `S09` 사용자별 저장소 ACL, `S29` 이미 발생한 방어자 주의 분산은 기본 시작 입력에서 제거했다. 저장 데이터의 **존재 → 공격자의 열람 가능 → 실제 확보**는 TECH 결과를 통해 순서대로 이어져야 한다. 지상국 이용권은 계약·대여로 얻는 이용 범위이고 내부자·제공자 침입과 같지 않다.

### 화면에서 확정하는 33개 속성·계산 필드

| 화면 필드 | 위치 | 선택지·값 | 말단 코드 |
| --- | --- | --- | --- |
| 요소 유형·이름·소속 (`node_identity`) | system DFD | the 35 MS-TMT stencil types; existing satellite, ground, user or partner group | S01, S13, S14 |
| 흐름 유형·양 끝·방향 (`flow_topology`) | system DFD | Intra Segment Link; Crosslink Communication; Uplink or Downlink Communication; Ground to Ground Communication; User IO; Space Environment Signals; Generic Space System Data Flow | S02, S17, S19, S22, S25, S27 |
| 흐름에 실리는 데이터 종류 (`flow_content`) | data-flow properties | command; command response; status/event telemetry; payload/science data; file/image/table; design/configuration; credential/key; log/bus frame; PNT/time; user tasking; ground schedule; unspecified | S02, S17, S22, S25, S27 |
| 명령 인증 사용 여부 (`command_auth`) | command-flow properties | used; not used; unknown | S06 |
| 내용 암호화 사용 여부 (`content_encryption`) | data-flow properties | used; not used; unknown | S30 |
| 버스 송신원 인증 (`bus_integrity`) | bus-flow properties | source authenticated; not authenticated; unknown | S27 |
| RF/광 링크 범위 (`rf_link_class`) | RF/optical flow and attacker equipment | VHF; UHF; S; L; X; Ka; optical; unknown | S18, S17 |
| 저장 데이터 종류·공개 범위 (`store_inventory`) | data-store properties | design/configuration; command/procedure history; credential/key; software image/update/table; bus frame; status/event; payload/science; AI model/training data; partner feed | S07, S16, S22 |
| 실제로 수행하는 명령 동작 (`process_action`) | relevant process properties | telemetry/data export; diagnostic; mode change; configuration/table write; software/image update; command/mission tasking; bus forwarding; time setting; sensor/actuator control; safe recovery | 직접 명령 가지의 `func/2`, S10, S11, S12, S21 |
| Safe 상태에서 호출되는 동작 (`safe_action`) | C&DH or command-consuming process properties | selected actions that remain callable in safe mode | S12 |
| 감시·기록·FDIR 기능 (`monitor_log_fdir`) | C&DH, OS, or store properties | watchdog/FDIR; status/event logging; bus logging; security monitoring | S10, S16 |
| 이미지·파일·테이블 적재 (`update_load`) | Boot Loader, OS, C&DH, or relevant payload properties | boot image; firmware; software package; configuration table; payload file | S11 |
| 탑재체의 호스트·게이트웨이 (`payload_host_relation`) | hosted payload and bus gateway | host satellite selected; gateway/bus flows drawn | S13 |
| 지상국의 임무별 역할 (`ground_mission_role`) | ground station properties per mission | primary; backup; provider/third party; unknown | S14 |
| 센서·추적·시간원 기능 (`sensor_function`) | PNT, payload, attitude, tracking, or generic sensor process | PNT receive; time source; optical/radar observation; relative navigation; environmental sensing; actuator input | S21, S25 |
| AI 모델 사용·입력 (`ai_model_use`) | model-consuming process | AI/ML model used; model source selected from drawn store/flow | S15 |
| 물리·시험·도킹 인터페이스 (`physical_interface`) | actual RPOD, test, debug, sensor or relevant process | test/debug; docking/robotic; optical observation; target electronics exposure | S20, S26 |
| 인증 처리 요소와 명령 흐름 연결 (`auth_processor_flow`) | advanced side-channel branch | processor actually handling the selected command flow | S31 |
| 위성별 시작 모드 (`satellite_start_mode`) | satellite group in scenario | pre_launch; operational; safe | S04 |
| 공개 자료 목록 (`public_artifact`) | scenario public-source catalogue | design/configuration material; component information; published weakness source; command/procedure documentation | S07 |
| 초기 공격 장비 (`attacker_equipment`) | attacker assumptions tab | RF receiver; RF transmitter; jammer; PNT/control spoofer; RF/power/EM/thermal/timing instrument; laser/HPM asset; kinetic asset; controlled orbital asset; decoy | A02, A03, A04, A05, A07, A08, A09, S23 |
| 초기 공격 도구 (`attacker_initial_tool`) | attacker assumptions tab | exploit; payload; malformed-frame generator; command/PDU crafting tool | A06 |
| 초기 자격·키 (`attacker_initial_credential`) | attacker assumptions tab | service credential; command key; provider customer account | A11 |
| 새 자원 조달 경로 (`attacker_procurement`) | attacker assumptions tab | RF equipment; exploit/payload; commercial ground service; launch service; jammer; spoofer; directed-energy asset; kinetic asset | A12 |
| 초기 서비스 이용권 (`attacker_initial_service_right`) | attacker assumptions tab | schedule; RF receive; RF transmit; data egress | A10 |
| Entry·대상·IMP (`scenario_focus`) | scenario tab | Entry DFD object; target DFD object; IMP-0007 through IMP-0014 | A01 |
| 시간·궤도·위치 (`scenario_window`) | scenario tab | start/end time; orbit/ephemeris or ground location; selected station activity | C01, C02, C04, C05, C06 |
| 외부 사건 (`scenario_external_event`) | scenario tab | space weather; pass transition; handover | S28 |
| 지상 DFD 방향 경로 계산 (`derived_ground_path`) | computed from system DFD | Entry to service through actual forwarding processes and data kinds | C03 |
| RF·교차링크 접촉 계산 (`derived_rf_contact`) | computed from DFD and scenario | uplink; downlink; crosslink at a specific window | C01, C02 |
| 지상국 활성 계산 (`derived_ground_active`) | computed from station selection and scenario | station active for this mission in this interval | C04 |
| 물리 접근·조사 계산 (`derived_physical_opportunity`) | computed from attacker asset and scenario | laser/HPM line of sight and exposure; proximity/docking; kinetic intercept | C05 |
| 측면 채널 관측 계산 (`derived_side_channel`) | advanced scenario computation | ATLO bench measurement; explicitly exposed EM/power/thermal channel | C06 |

저장소의 데이터 종류는 복수 선택으로 하고, 공개 범위는 자료 단위로 둔다. 명령 인증과 내용 암호화는 **화살표의 속성**이다. `process_action`은 모든 프로세스에 동일한 체크리스트를 표시하지 않고 해당 스텐실과 실제 명령 흐름에 맞는 후보만 표시한다. `safe_action`은 그중 Safe 상태에서도 호출되는 동작이다. 재전송 방지 방식·성공 여부를 독립적인 기본 체크박스로 두지 않는다.

### 원본 35개 스텐실의 속성 패널

| MS-TMT 원본 스텐실 | 표시할 속성 그룹 |
| --- | --- |
| Generic Space System Process | 요소 유형·이름·소속, 실제로 수행하는 명령 동작, 감시·기록·FDIR 기능, 이미지·파일·테이블 적재, 센서·추적·시간원 기능, AI 모델 사용·입력, 물리·시험·도킹 인터페이스 |
| Generic Space System Data Store | 요소 유형·이름·소속, 저장 데이터 종류·공개 범위 |
| Generic External Entity | 요소 유형·이름·소속 |
| Generic Space System Data Flow | 흐름 유형·양 끝·방향, 흐름에 실리는 데이터 종류, 명령 인증 사용 여부, 내용 암호화 사용 여부 |
| Generic Trust Line Boundary | 요소 유형·이름·소속 |
| Generic Trust Border Boundary | 요소 유형·이름·소속 |
| Free Text Annotation | 공격 규칙용 선택 속성 없음 |
| OS Process | 요소 유형·이름·소속, 실제로 수행하는 명령 동작, 감시·기록·FDIR 기능, 이미지·파일·테이블 적재, 물리·시험·도킹 인터페이스, 인증 처리 요소와 명령 흐름 연결 |
| Boot Loader | 요소 유형·이름·소속, 실제로 수행하는 명령 동작, 이미지·파일·테이블 적재, 물리·시험·도킹 인터페이스 |
| Space Segment Attitude Control Module Process | 요소 유형·이름·소속, 실제로 수행하는 명령 동작, 센서·추적·시간원 기능 |
| Space Segment Thermal Control Module Process | 요소 유형·이름·소속, 실제로 수행하는 명령 동작, 센서·추적·시간원 기능 |
| Space Segment Communication Module Process | 요소 유형·이름·소속, 실제로 수행하는 명령 동작, Safe 상태에서 호출되는 동작 |
| Space Segment Propulsion Module Process | 요소 유형·이름·소속, 실제로 수행하는 명령 동작, 센서·추적·시간원 기능 |
| Space Segment Electrical Power Module Process | 요소 유형·이름·소속, 실제로 수행하는 명령 동작, 센서·추적·시간원 기능 |
| Space Segment Command and Data Handling Module Process | 요소 유형·이름·소속, 실제로 수행하는 명령 동작, Safe 상태에서 호출되는 동작, 감시·기록·FDIR 기능, 이미지·파일·테이블 적재, 인증 처리 요소와 명령 흐름 연결 |
| Space Segment RPOD Module Process | 요소 유형·이름·소속, 실제로 수행하는 명령 동작, 센서·추적·시간원 기능, 물리·시험·도킹 인터페이스 |
| Space Segment PNT Payload Module Process | 요소 유형·이름·소속, 실제로 수행하는 명령 동작, 센서·추적·시간원 기능 |
| Space Segment Scientific Payload Module Process | 요소 유형·이름·소속, 실제로 수행하는 명령 동작, 센서·추적·시간원 기능, AI 모델 사용·입력, 탑재체의 호스트·게이트웨이, 이미지·파일·테이블 적재 |
| Ground Segment Transmission and Reception Module Process | 요소 유형·이름·소속, 지상국의 임무별 역할, 실제로 수행하는 명령 동작 |
| Ground Segment Tracking and Ranging Module Process | 요소 유형·이름·소속, 지상국의 임무별 역할, 센서·추적·시간원 기능 |
| Ground Segment Command Module Process | 요소 유형·이름·소속, 실제로 수행하는 명령 동작, 지상국의 임무별 역할, 감시·기록·FDIR 기능 |
| Ground Segment Payload Process Module Proces | 요소 유형·이름·소속, 실제로 수행하는 명령 동작, AI 모델 사용·입력 |
| Ground Segment Mission Analysis Module Process | 요소 유형·이름·소속, 실제로 수행하는 명령 동작, 지상국의 임무별 역할 |
| Ground Segment Access Terminal Module Process | 요소 유형·이름·소속, 실제로 수행하는 명령 동작 |
| User Segment Transmission and Reception Module Process | 요소 유형·이름·소속, 실제로 수행하는 명령 동작 |
| File System | 요소 유형·이름·소속, 저장 데이터 종류·공개 범위, 감시·기록·FDIR 기능 |
| Database | 요소 유형·이름·소속, 저장 데이터 종류·공개 범위, 감시·기록·FDIR 기능 |
| User | 요소 유형·이름·소속 |
| Space Environment | 요소 유형·이름·소속 |
| Intra Segment Link | 흐름 유형·양 끝·방향, 흐름에 실리는 데이터 종류, 버스 송신원 인증, 내용 암호화 사용 여부 |
| Crosslink Communication | 흐름 유형·양 끝·방향, 흐름에 실리는 데이터 종류, 명령 인증 사용 여부, 내용 암호화 사용 여부, RF/광 링크 범위 |
| Uplink or Downlink Communication | 흐름 유형·양 끝·방향, 흐름에 실리는 데이터 종류, 명령 인증 사용 여부, 내용 암호화 사용 여부, RF/광 링크 범위 |
| Ground to Ground Communication | 흐름 유형·양 끝·방향, 흐름에 실리는 데이터 종류, 명령 인증 사용 여부, 내용 암호화 사용 여부 |
| User IO | 흐름 유형·양 끝·방향, 흐름에 실리는 데이터 종류, 명령 인증 사용 여부, 내용 암호화 사용 여부 |
| Space Environment Signals | 흐름 유형·양 끝·방향, 흐름에 실리는 데이터 종류, RF/광 링크 범위 |

## 계산 생산자와 Rule 작성 전 검증 경계

| 계산 | 입력 계약 | 현재 판정 |
| --- | --- | --- |
| C01 | 흐름 유형·양 끝·방향, RF/광 링크 범위, 초기 공격 장비, 시간·궤도·위치 | specified; existing RF contact producer only |
| C02 | 흐름 유형·양 끝·방향, 시간·궤도·위치 | specified; existing ISL contact producer to be checked against DFD |
| C03 | 흐름 유형·양 끝·방향, 흐름에 실리는 데이터 종류, Entry·대상·IMP | DFD 경로를 전처리해 Route ID의 `link/4`·`carries/2` 출력; `hacl` 미사용 |
| C04 | 지상국의 임무별 역할, 시간·궤도·위치 | 기존 지상국 접촉 계산 재사용; 선택·운용 지상국과 Flow ID·임무를 `link/4`에 결합 |
| C05 | 물리·시험·도킹 인터페이스, 초기 공격 장비, 시간·궤도·위치 | 기존 궤도 기하 계산 재사용; 공격 자산별 효과 확인 필요 |
| C06 | 인증 처리 요소와 명령 흐름 연결, 물리·시험·도킹 인터페이스, 초기 공격 장비, 시간·궤도·위치 | 기존 규칙은 관측 사실을 입력받음; 관측 가능성 계산은 별도 |

현재 [SatVAL 시나리오 코드](../satval_input_generator/main.py)는 RF 지상국↔위성 접촉과 위성 간 접촉을 계산하고, 창별 증거를 압축한 `linkCapable`·시간 순서 fact를 출력한다. 따라서 C04의 접촉 부분과 C05의 궤도 기하 부분은 **기존 계산을 재사용**한다. C03은 지상 DFD 경로를 전처리해 Route ID의 `link/4`로 압축하고, C04는 접촉을 임무·Flow ID·운용 지상국에 붙인다. C05는 공격 자산별 물리 기회, C06은 계측 가능성 확인이 필요하다. 이를 참조하는 1,148개 표시 행은 새 조건으로 실행 검증된 경로가 아니다. 특히 C05의 도킹·레이저·충돌과 C06의 인증 처리 측면 관측을 RF 접촉만으로 참으로 만들지 않는다. [코드별 대응](sparta-primitive-closure.md#c03c06-기존-satval-계산과-새-모델의-접점)을 확인한다.

## 일치성 검증

- 314개 보관 연결 중 공식 설명에서 인용한 source/target 문구의 문자열 일치 실패 0건, 경로의 존재하지 않는 연결 ID 0건.
- 44개 유지·추가 시작 코드 모두 최소 하나의 시작/연결/보조 조건에서 참조된다. 35개 스텐실 이름을 `SPACE.tb7`에서 직접 확인했다.
- 기존 결과 분기가 동일 `TECH → IMP` 쌍에서 하나의 연결 ID로 합쳐지던 오류를 고쳤다. 8개 IMP별 독립 열거의 누락·초과는 0건이다.
- 검증 단위는 **SPARTA 원문을 따른 설계상 공격 경로**다. 실제 위성의 설정, 경로 범위 결합, 물리 기하, 명령 인증 결과, 실행 성공은 이후 입력과 규칙 실행으로 검증한다.

## 근거 데이터

- [경로·연결·보조 관계·OR/AND·원문 근거 전체 데이터](../tmp/sparta-xlsx-review-20261202/graph-static-contract-v3.json)
- [35개 스텐실·33개 화면 필드·44개 시작 코드 매핑](../tmp/sparta-xlsx-review-20261202/static-schema-v3.json)
- [독립 경로 열거 검증 결과](../tmp/sparta-xlsx-review-20261202/v3-path-verification.json)
