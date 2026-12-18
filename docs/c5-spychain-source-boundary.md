# C5 SpyChain Scenario 5: 원문, GT, v2 규칙 대조

## 근거와 입력

- 사례: [SpyChain 논문](https://arxiv.org/pdf/2510.06535), PDF 4쪽 위협 모델, 7쪽 Scenario 5와 공격 순서, 8–9쪽 구현, 11쪽 SPARTA 대응표. NOS3 시뮬레이션 사례다.
- 기법: [SPARTA 현행 목록](https://sparta.aerospace.org/technique/SPARTA)의 Description. `gt.txt`의 연결은 비교 대상이지 그 자체로 연결의 증거는 아니다.
- 프로젝트: [C5 DFD 및 설정](../examples/projects/c5-spychain-scenario5.satval-v2.json). 시스템 DFD에는 공격자를 넣지 않는다. 공급업체 **경계**만 그렸으며, 원문에 없는 포털·계정·업데이트 저장소는 만들지 않았다.

| 입력 | 내용 | 원문 근거 |
| --- | --- | --- |
| DFD | GNSS → cFS 버스 → Trigger Agent; Trigger → FIFO → Attack Agent; 텔레메트리 → 버스 → Attack Agent → radio → 기본 지상 수신단 | PDF 6–9쪽, Scenario 5 및 구현 |
| 공급업체 경계 | 제삼자 COTS 공급업체. 구체적 서비스는 없음 | PDF 4쪽 위협 모델 |
| 공격자 가정 1 | **하나의** 공급망 내부자 자원이 발사 전 두 앱을 수정할 수 있는 범위 | PDF 4, 7쪽. 실제 수정 경로는 불명 |
| 공격자 가정 2 | 기본 하향 흐름을 받을 RF 수신기, OFF 접촉 가정 | PDF 4, 9쪽. 실제 좌표·시각 계산 없음 |
| 원문에 명시된 사전 지식 | 대상 비행 소프트웨어와 텔레메트리 전달 구조를 이미 안다는 서술을 예시의 근거 메모에 보존한다. 현재 목표 경로에서 소비하지 않으므로 공격자 자원이나 `static.P` 사실로 추가하지 않는다. | PDF 4쪽 §3.1. 조사·확보 경위는 불명 |
| 시작 모드 | `pre_launch` | PDF 7쪽 앱 삽입 시점. 발사 후 상태까지 동시에 입증하지 못함 |
| 사건 가정 | `scenarioEvent(nos3_sat,geofence_trigger)` | PDF 7쪽 §4.3 Scenario 5가 GNSS로 궤도 삽입을 감지했다고 명시한다. OFF에서는 궤도 계산값이 아니라 원문 기반 가정으로 표시한다. |
| 계산 목표 | `IMP-0011`: `impact(nos3_sat,'IMP-0011')` | PDF 7–9쪽의 악성 앱이 임무 텔레메트리를 radio 하향 흐름에 추가하고 공격자가 같은 흐름을 포착한다. [현행 SPARTA IMP-0011](https://sparta.aerospace.org/technique/IMP-0011/)의 능동적 데이터 전달·복제 사례에 해당하는 조건부 가지다. 역사적 `IMP-0006`은 [폐기](https://sparta.aerospace.org/technique/IMP-0006/)됐다. |

NOS3 구현에서는 radio가 단일 기본 지상국 endpoint로 전송하므로 연구진은 그 수신단을 공격자 수신단으로 **가정**했다(PDF 9쪽). DFD의 기본 수신단과 공격자 RF 수신 자원은 서로 다른 ID이며 같은 하향 흐름을 대상으로 한다. OFF 링크는 계산된 궤도 결과가 아니다.

## REC 지식 경로 재검토

| 확인 항목 | 현재 C5 설정·규칙 | 판정 |
| --- | --- | --- |
| 공격자의 사전 지식 | 논문 §3.1의 **이미 알고 있음**은 프로젝트의 공격자 가정 근거 메모에 남겼다. C5 목표 경로에서 사용하지 않는 `initialKnowledge/2`와 V2-0595는 제거했다. | `static.P`에 지식 사실을 임의로 넣지 않고, REC를 수행했다는 결론도 만들지 않는다. |
| 공개 자료 조사 | 논문은 cFS가 공개 소프트웨어라고 명시한다. 기존 V2-0033과 V2-0041은 각각 `publiclyAvailable`에서 REC-0001.01/.04의 결과를 도출한다. | 공개 cFS 일반 자료는 소프트웨어 조사 경로의 후보지만 대상 위성의 전체 소프트웨어·버스 설계가 공개됐다는 근거는 없다. 현재 C5에는 `publiclyAvailable` 사실을 추가하지 않는다. |
| 비공개 자료 확보 | 기존 V2-0032와 V2-0040은 `attackerDataCopy`를 요구한다. 논문은 공급업체가 개발 과정에서 시스템을 이해할 수 있다고 설명하지만, 특정 설계 자료의 열람·복사를 기술하지 않는다. | `attackerDataCopy`나 저장소를 가정해 REC 조사·확보 경로를 만들지 않는다. |
| 후속 기법에서 지식 사용 | V2-0460은 두 `knowledge/2` 결과를 사용하지만 쓰기 가능한 업데이트 패키지 저장소를 추가로 요구한다. C5의 V2-0594와 V2-0559는 지식을 입력으로 사용하지 않는다. | 현재 IMP 목표 증명에는 두 지식 사실이 사용되지 않는다. REC를 목표까지의 선행 TECH로 강제하거나 기존 규칙에 불필요한 지식 조건을 추가하지 않는다. |

따라서 C5 화면에는 사전 지식을 **획득 경로 미상의 원문 가정**으로 보존한다. REC-0001.01/.04는 그 지식에 대응하는 기법으로 설명할 수 있지만 현재 공격 그래프에서 **수행이 증명된 노드**로 표시하지 않는다. 공개 조사 또는 비공개 확보 경로와 지식을 실제로 소비하는 후속 기법이 근거로 확인되면 각각 별도의 OR 가지로 검토한다.

## GT 단계별 판정

| GT 기법 | XSB 결과와 사용 규칙 | 원문 판정 |
| --- | --- | --- |
| `REC-0001.01`, `.04` | 두 지식 결과와 REC 노드 모두 현재 C5 목표 그래프에서 미도출. | 논문은 cFS·OS·텔레메트리 구조를 **이미 안다고 가정**하지만(PDF 4쪽), 조사·확보 행위를 설명하지 않는다. 지식 자체는 근거 메모에 보존하고 REC 수행은 주장하지 않는다. |
| `IA-0009.02` | 새 V2-0593으로 `initialAccess(nos3_sat,vendor)` 도출 | [SPARTA Vendor](https://sparta.aerospace.org/technique/IA-0009/02/)의 신뢰된 납품 권한에 공급망 내부자 접근을 연결했다. 원문에 업체 전산망 침해는 없어 확신도 **M**. 기존 포털·자격 경로 V2-0155도 유지한다. |
| `IA-0001.02` | V2-0594로 두 `compromisedSoftwareModule/2` 도출 | [SPARTA Software Supply Chain](https://sparta.aerospace.org/technique/IA-0001/02/)은 통합 전 소프트웨어 변경을 포함한다. 초기 접근 입력은 수정 **가능 범위**이고, 규칙 적용이 공격 행동이다. 기존 업데이트 저장소 경로도 유지. **H**. |
| `PER-0002.01` | 하드웨어 백도어 미도출 | **논문 표 3은 이 ID를 명시적으로 매핑한다**(PDF 11쪽). 다만 Scenario 5의 구체적 구현은 cFS 앱과 FIFO이며(PDF 7–8쪽), [현행 SPARTA Hardware Backdoor](https://sparta.aerospace.org/technique/PER-0002/01/)가 설명하는 물리 설계·저수준 재진입 경로가 별도로 확인되지는 않는다. 저자 분류는 보존하되 현재 DFD 사실만으로 해당 규칙을 자동 도출하지 않는다. |
| `EX-0010` | 기존 V2-0559가 `compromisedSoftwareModule`을 받아 `malwareInstalled(nos3_sat)` 도출 | 두 앱의 통합과 발사 후 실행, PDF 7–8쪽. 단일 정적 시작 모드로 발사 후 시점까지 입증하지는 못한다. 일반 악성 앱이라는 사실만으로 `EX-0010.03` Rootkit이나 `EX-0010.05` Process Injection을 도출하던 과대 추론 규칙 V2-0251·0253은 제거했다. |
| `EX-0002` | V2-0225로 `timedExecution(nos3_sat,geofence)` 도출 | 논문은 GNSS로 궤도 삽입을 판단한다(PDF 7쪽). [SPARTA PNT Geofencing](https://sparta.aerospace.org/technique/EX-0002/)과 맞다. `scenarioEvent`는 논문 근거를 단 **발생 가정**이다. TLE·시각으로 계산한 결과는 아니다. |
| `DE-0012` | 공유 파일 가지 V2-0592와 원문 사건을 받는 V2-0596으로 `evasionEffect(...,component_collusion)` 도출 | [SPARTA Component Collusion](https://sparta.aerospace.org/technique/DE-0012/)은 trigger agent가 임무 상태를 기다렸다가 공유 file 또는 bus에 쓰고 다른 agent가 읽는 예를 든다. V2-0596은 `EX-0002 → DE-0012` 가지를 보여준다. 시간 트리거가 없는 일반 파일 협력 V2-0592도 독립 OR 가지로 유지한다. |
| `EXF-0003.02` | 기존 V2-0186의 일반 하향 포착 가지와 V2-0563의 협력 모듈 가지 모두 충족 | [SPARTA Downlink Exfiltration](https://sparta.aerospace.org/technique/EXF-0003/02/)은 위성 하향 자료의 공격자 수신을 설명한다. 동일 head에 두 증명이 있어 그래프가 반드시 C5 협력 경로를 선택하지는 않는다. |
| `IMP-0006` | 현행 목표 없음 | [폐기된 Theft](https://sparta.aerospace.org/technique/IMP-0006/)를 v2 목표로 되살리지 않는다. |
| `IMP-0012` | 별도 목표로 시험하면 `IA-0009.02 → IA-0001.02 → EX-0010 → IMP-0012`와 `IA-0009.02 → IA-0001.02 → DE-0012 → IMP-0012`의 증명이 나온다 | [SPARTA의 구현 조작 정의](https://sparta.aerospace.org/technique/IMP-0012)는 실행 코드 자체의 변경을 다룬다. C5의 악성 앱 통합에 해당하지만 **텔레메트리 탈취 목표의 동등어는 아니다**. |
| `IMP-0011` | 새 V2-0597이 `EXF-0003.02`의 `capturedTraffic`과 **동일 하향 흐름**에 대한 악성 앱의 텔레메트리 공급, `DE-0012`의 협력 상태를 함께 받아 `impact(nos3_sat,'IMP-0011')` 도출 | [SPARTA의 명령·데이터 흐름 조작 정의](https://sparta.aerospace.org/technique/IMP-0011/)에는 보호된 텔레메트리를 무단 목적지로 복제·전달하는 Collect 예시가 있다. [SpyChain §4.6](https://arxiv.org/pdf/2510.06535)은 Attack Agent가 기존 radio socket에 텔레메트리를 주입한다고 명시한다. 규칙은 위성·앱·radio·하향 흐름 인자를 열어 두며 기존 predicate만 사용한다. **M**: DFD의 흐름은 가능한 경로이고 실제 피해 관측을 뜻하지 않는다. |

웹 C5의 기본 증명에는 **공급망 접근 → 두 악성 앱 통합 → 악성 코드 → GNSS 트리거 → 파일 협력 → 하향 자료 포착 → 명령·데이터 흐름 조작** 가지가 있다. 이는 `IMP-0011`에서 끝난다. 원문의 사전 지식은 이 증명에 사용되지 않으므로 근거 메모에만 남긴다. `PER-0002.01`은 논문 표 3의 저자 매핑과 현행 SPARTA 정의·Scenario 5 구현 사이에 간격이 있어 GT 순서를 자동 완성하지 않았다. EXF에는 직접 하향 수신이라는 별도 OR 가지가 있지만, 수신만으로 IMP를 도출하지 않는다. 웹에서 선택한 출발점은 Trigger Agent이며 공급망 접근 사실이 이 요소에 연결된다.

## 실행 검증

`tests/verify_c5_source_boundary.py`는 웹 `compileModel`과 Python `generate_static`으로 실제 프로젝트를 변환하고 XSB로 규칙을 평가한다. [static.P](../tmp/c5_source_boundary/static.P), [검증 결과](../tmp/c5_source_boundary/verification.json).

- static 사실 59개, OFF 임무 링크 1개, 명시적 공격자 접촉 링크 1개. XSB **26/26** 확인 통과. 이 가운데 `IMP-0011` 도출, 근거 없는 `knowledge/2` 및 `EX-0010.03`·`EX-0010.05` 미도출도 확인했다.
- 공급망 가지의 누락 조건 검증 `tests/verify_c5_supplier_access.py`: XSB **13/13** 통과.
- 공유 파일 가지의 누락 조건 검증 `tests/verify_c5_file_collusion.py`: XSB **4/4** 통과.
- [별도 구현 조작 목표 그래프](../tmp/c5_alternative_impact/verification.json): Docker MulVAL 성공, **35개 노드·53개 간선**. 공급망 진입·두 앱 변경·악성 코드·공유 파일 협력·`IMP-0012` 포함. Rootkit, Process Injection, `DE-0007` 가지는 없음.
- [하향 자료 포착 증명 그래프](../tmp/c5_exfil_chain/verification.json): 별도 `EXF-0003.02` 목표의 MulVAL 그래프 **49개 노드**. `IA-0009.02 → IA-0001.02 → EX-0010 → EX-0002 → DE-0012 → EXF-0003.02` 가지가 실제로 나타난다. 직접 하향 포착이라는 별도 OR 가지도 존재한다.
- [웹 API 종단 검증](../tmp/c5_web_analysis/verification.json): 저장된 C5 프로젝트를 웹 입력 변환·static 생성·MulVAL 그래프 파싱까지 통과시켰다. `IMP-0011` 목표 **51개 노드·78개 간선**. 원문 사건을 제거하면 `EX-0002` 가지가 사라지고 일반 파일 협력 가지는 남는다. 악성 앱 → radio 흐름을 제거하면 수동 EXF는 도출되지만 IMP는 미도출된다.
- 규칙 구조 검사에서 미선언 signature, 생산되지 않는 의존성, 미결합 head 인자, 구조적 미도달 head는 각각 **0개**. 웹 `pnpm build` 통과.

`pre_launch`와 궤도 삽입 사건, OFF 접촉을 한 정적 입력에 둔 것은 논문의 **서로 다른 시점**의 조건을 공격 기회로 투영한 것이다. XSB의 도출은 특정 시각에서 실제 접촉과 실행이 함께 발생했다는 물리·시간 검증이 아니다. 시각·궤도·위치가 없는 이 논문 사례에서 OFF 접촉과 사건 발생은 각각 명시적 가정으로 보존한다.

과대 추론을 제거한 이유는 [EX-0010.03](https://sparta.aerospace.org/technique/EX-0010/03/)이 상태 보고 메커니즘에 개입하는 rootkit을, [EX-0010.05](https://sparta.aerospace.org/technique/EX-0010/05/)가 정상 온보드 프로세스 안의 코드 실행을 각각 요구하기 때문이다. 악성 앱과 OS 또는 telemetry handler가 같은 위성에 있다는 사실은 어느 행위도 입증하지 않는다. 해당 두 일반 가지는 생성기 `v2_remaining.py`에서도 제거했으며, 더 구체적인 기존 `EX-0010.05` 보조장치 가지는 유지한다.
