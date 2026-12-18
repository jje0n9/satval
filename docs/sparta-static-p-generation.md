# SPARTA `static.P` 생성 및 검증

> 전체 그래프 말단 44개와 이 생성기의 생산 가능 여부는 [primitive 전체 말단 재검토](sparta-primitive-readiness.md)에 기록했다. 일부 공격 가지는 계산 근거가 없어 미해결이다.

이 문서는 확정한 [primitive 선언](../sparta_rules/primitive_declarations.P)을 실제 DFD·공격자 가정·시나리오 입력으로 생성하는 절차다. 기존 SatVAL의 **궤도·RF 계산 코드**만 재사용한다. 기존 `SatVAL_rules.P`의 공격 규칙과 `hacl`은 새 모델 입력에 사용하지 않는다. [C03~C06 설계 판정](sparta-primitive-closure.md#c03c06-기존-satval-계산과-새-모델의-접점)을 실행 가능한 코드로 옮겼다.

## 입력과 출력

| 파일 | 내용 | DFD/UI 위치 |
| --- | --- | --- |
| `system.json` | `assets`, `units`, `flows`, `ground_roles`, `public_material` | TMT형 스텐실·캔버스·요소/화살표 속성 |
| `settings.json` | `entry_points`, 위성별 `initial_modes`, `attacker`, 지상국 운용 창, 물리 기회 요청, `goal` | 시나리오와 공격자 초기 자원 탭 |
| 기존 SatVAL `scenario.yaml` | TLE·지상국 위치·RF 프로필·분석 기간 | 시나리오 계산 입력. `additional_ground_stations`에 파일 경로나 설정 객체를 여러 개 둘 수 있음 |
| `static.P` | 27개 선언 안의 시작 사실과 `attackGoal` 질의 | MulVAL 입력 |
| `static.evidence.json` | 각 사실의 DFD/시나리오 출처와 미충족 계산 조건 | 감사·UI 진단 |

실행 예:

```powershell
.\.venv\Scripts\python.exe -m sparta_rules.static_generator `
  --system examples/sparta_static_demo/system.json `
  --settings examples/sparta_static_demo/settings.json `
  --orbit-scenario examples/e01_rf_replay_from_scratch/scenario.yaml `
  --out examples/sparta_static_demo/static.P
```

Windows에서 프로젝트 경로에 한글이 있을 때 JPype는 쓰기 가능한 ASCII 임시 경로를 필요로 한다. 기존 SatVAL의 `SATVAL_JAVA_CACHE`에 적절한 경로를 설정해야 실행할 수 있다. 현재 검증에서는 `C:\Temp`를 사용했다. `--orbit-scenario`를 생략하면 DFD/가정 사실과 C03 지상 경로만 생성하며 RF·물리 접촉을 참으로 추정하지 않는다.

## C03 지상 경로

`flow/3`의 방향을 따라 같은 `carries` 종류가 모든 구간을 지나야 한다. 중간 프로세스에는 `func(Unit,data_forward)`가 있어야 한다. 한 화살표는 그 Flow ID로 `link(...,ground_network)`를 만들고, 두 화살표 이상은 결정적 `route_*` ID를 쓴다. 모든 단순 경로를 순회하며 Route별 구성 Flow와 중간 요소를 증거 파일에 기록한다. 경로 수가 설정한 안전 상한을 넘으면 오류로 중단하고 사실을 조용히 누락하지 않는다. 이 링크는 **전달 가능성**이며 로그인이나 권한이 아니다.

## C04 RF·교차링크

지상국 링크에는 DFD 상·하향 Flow, 해당 위성과 지상국의 `groundRole`, SatVAL 시나리오의 동일 ID 프로필, 그리고 `station_operations` 운용 창이 모두 필요하다. 기존 `eval_ground_flags`가 분석 시간에 실제 물리 접촉과 프레임 호환을 계산할 때 각각 `rf_signal`, `rf_frame`을 그 Flow ID에 기록한다. 지상국 여러 개는 SatVAL 시나리오의 `additional_ground_stations` 목록으로 처리한다. 임무 지상국 운용 창이 없으면 기하학상 보이더라도 그 지상국 링크를 출력하지 않는다.

공격자 RF 자원은 DFD에 그리지 않는다. `attacker.initial_control` 또는 `procurement_options`의 수신기·송신기·재머 자원을 `attacker_rf_targets`로 기존 DFD 상·하향 Flow에 명시적으로 결합한다. 현행 SatVAL 시나리오의 **하나인 공격자 RF 프로필/위치**를 그 자원들의 접촉 계산에 사용한다. 하향 재밍은 공격자 재머와 지상 수신기의 접촉 및 같은 시점의 정상 하향 수신을 함께 확인해 `link(Jammer,GroundReceiver,DownlinkFlow,rf_signal)`로 낸다. 재머로 `rf_frame`이나 방해 성공을 만들지 않는다. 공격자 자원의 통제 여부와 실제 명령 수락은 후속 rule에서 별도로 검사해야 한다.

위성 간 RF 교차링크는 기존 SatVAL의 거리·지구 가림·ISL 프로필 판정을 Flow ID에 연결한다. 이 판정은 시나리오에 설정된 최대 ISL 거리와 프로토콜·신뢰·인증 프로필을 사용한다. **광 교차링크의 지향 계산은 현행 SatVAL 코드에 없으므로** `optical_*` 사실을 만들지 않고 `unresolved`에 기록한다. 모든 링크의 구체 접촉 시각은 증거 JSON에 남고 그래프에는 창별 노드를 만들지 않는다.

## C05 물리 기회

`physical_requests`는 공격 자원의 종류, 대상 DFD 요소, 시나리오 위치/궤도, 최대 작동 거리, 필요한 노출·접속 인터페이스를 지정한다. SatVAL 궤도 계산으로 거리·시선이 맞는 시각이 있을 때만 `physicalOpportunity(Resource,Target,Kind)`를 낸다. 레이저·고출력 전자파 자산에는 목표 지향 설정이, 도킹에는 도킹 인터페이스·접근 사건·상대속도 한계가, 시험 접근에는 Entry로 선택한 시험 요소·인터페이스·시험 접근 사건이 추가로 필요하다. 물리 기회는 자산 통제·공격 성공이 아니다.

## C06 측면 채널

`sideChannelObservable/3`은 `static.P`에 넣지 않는다. [관측 규칙](../sparta_rules/observation_rules.P)은 같은 프로세서에 대해 계측 자원 통제, C05 관측 기회, 명시된 `em_exposure`/`thermal_exposure`/`power_exposure` 인터페이스를 AND로 연결한다. 공격 위성에 장착한 장비는 공격자 탭의 `mounted_equipment`에서 지정하고, 두 자원 모두 통제해야 한다. 여기서 `componentOf(Instrument,Platform)`은 **공격자 탭의 장착 관계**이며 공격자를 DFD에 그리는 것이 아니다. `authProcessorFor/2`는 나중에 인증 자료 복원 rule을 작성할 때 해당 명령 Flow와 결합한다.

## 실행 검증 범위

`examples/sparta_static_demo/static.P`에는 실제 2026-05-14 SatVAL 시나리오를 계산한 57개 fact가 있다. 같은 폴더의 증거 JSON은 각 fact의 출처와 미충족 조건을 보여준다. 구조 테스트는 지상 경로의 전달 기능·데이터 종류, 미계산 RF 사실 배제, 재머의 프레임 사실 배제를 확인했다. Orekit 통합 테스트는 실제 지상국 RF 접촉, 운용 창을 제거했을 때 링크 배제, 레이저 조준 조건, EM 노출 정보 누락 시 관측 기회 배제를 확인했다.

현재 파일은 **primitive 생성과 C06 기반 규칙**까지다. 220개 TECH의 `interaction_rule`과 IMP까지의 MulVAL 실행, XSB 기반 그래프 검증은 여기에 포함되지 않는다. 또한 광 링크 지향, 자원별 독립 RF 프로필, 실제 프로세서의 비공개 노출 여부는 확인되지 않은 상태에서 사실을 생성하지 않는다. 따라서 `static.P`의 시작 조건이 준비됐다는 뜻이지, 모든 공격 시나리오의 성공이 검증됐다는 뜻은 아니다.
