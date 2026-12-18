# C1-S DHCP DDoS: DFD와 GT 비교

## 사건과 자료 범위

C1-S는 C1-D의 관제 VPN 및 AcidRain 실행 경로와 별개의 KA-SAT DHCP DDoS 경로다. Viasat은 2022-02-24 03:02 UTC부터 SurfBeam 2 계열 단말 또는 고객 구내 장비에서 집중된 악성 트래픽을 관측했고, Slowik은 인증된 고객 단말에 연결된 장비가 DHCP 요청을 보내 relay와 DHCP 서버를 거쳐 단말 이탈을 유발하는 예를 설명한다. 논문은 고객 장비의 최초 침해 방법과 봇넷 존재를 확정하지 않는다. Viasat의 초기 보고는 고객 개인 장비가 부적절하게 접근됐다는 증거를 찾지 못했다고 명시한다. 따라서 `customer_device`를 Entry로 고른 것은 GT 경로를 평가하기 위한 **분석 가정**이다.

- [Slowik 논문 3쪽](https://virusbulletin.com/uploads/pdf/conference/vb2024/papers/Reviewing-the-2022-KA-SAT-incident-and-implications-for-distributed-communication-environments.pdf#page=3), [5~6쪽](https://virusbulletin.com/uploads/pdf/conference/vb2024/papers/Reviewing-the-2022-KA-SAT-incident-and-implications-for-distributed-communication-environments.pdf#page=5), [10쪽](https://virusbulletin.com/uploads/pdf/conference/vb2024/papers/Reviewing-the-2022-KA-SAT-incident-and-implications-for-distributed-communication-environments.pdf#page=10), [16쪽 대응표](https://virusbulletin.com/uploads/pdf/conference/vb2024/papers/Reviewing-the-2022-KA-SAT-incident-and-implications-for-distributed-communication-environments.pdf#page=16)
- [Viasat 사건 보고](https://www.viasat.com/perspectives/corporate/2022/ka-sat-network-cyber-attack-overview/)
- [GT 정의](../paper_artifacts/rq1a_ground_truth/gt.txt), [웹 프로젝트](../examples/projects/c1-s.satval-v2.json)

## 문서에 근거한 DFD

```text
KA-SAT 고객 영역                         KA-SAT DHCP 서비스 영역
고객 연결 장비 → 인증된 가입자 단말 → DHCP relay → DHCP 서버
                    ↑                     ← 접속 판정 응답 ←
                    └──────── 접속 판정 응답 ─────────┘
                    │
                    └── 가입자 서비스 상향 데이터 ──→ KA-SAT 통신 인터페이스
```

| DFD 항목 | 스텐실 | 원문 근거와 모델링 범위 |
|---|---|---|
| 고객 연결 장비 | Generic Space System Process | 논문 3쪽의 `user device`, 5쪽의 고객 인접 장비. 단일 호스트 유형은 미상. |
| 인증된 가입자 단말 | User Segment Transmission and Reception Module Process | 논문 3쪽의 정상 AAA 인증 단말. 목표에서 이 단말의 네트워크 접속이 끊긴다. |
| DHCP relay | Generic Space System Process | 논문 3쪽의 중계 요소. 위치는 미상. |
| DHCP 서버 | Generic Space System Process | 논문 3쪽의 요청 판정과 거절 시 NAK 생성. 위치는 미상. |
| 고객 장비 → 단말 | User IO | 논문 3쪽의 DHCP 요청 입력. |
| 단말 → relay → 서버 | User IO, Generic Space System Data Flow | 논문 3쪽의 요청 전달 및 서버 통신. 중간 물리 장비를 특정하지 않는 논리 흐름. |
| 서버 → relay → 단말 | Generic Space System Data Flow, User IO | 논문 3쪽의 DHCP 응답 방향. **NAK 발생 자체는 시작 사실이 아니다.** |
| KA-SAT 및 통신 인터페이스 | 위성 영역, Space Segment Communication Module Process | Viasat 사건 보고의 KA-SAT 위성 광대역 서비스. 실제 탑재기 구성이나 위성 침해는 주장하지 않는다. |
| 단말 → KA-SAT 통신 인터페이스 | Uplink or Downlink Communication | 위성 광대역 서비스에서 가입자 데이터가 우주 구간으로 향하는 추상적 서비스 흐름. 특정 RF 접촉 창이나 프레임 수신 증거는 없다. |

고객 장비 → 단말 → DHCP relay → 서버의 세 요청 흐름에는 일반 분류 `user_request`를 선택했다. 단말과 relay의 `data_forward`, DHCP 서버의 `control_plane_input`은 논문 3쪽에 묘사된 중계와 네트워크 접속 요청 처리 기능에 대응한다. 서버 → relay → 단말에는 `network_admission`을 선택해 가입자 접속을 판정하는 응답 경로를 나타낸다. 이것은 **NAK 발생을 시작 사실로 고정하지 않는다.** 계산기는 요청 경로의 `groundPath(customer_device,dhcp_server,RouteId)`와 응답 경로의 `groundPath(dhcp_server,subscriber_terminal,ReplyRoute)`를 만든다. `provider_network`는 물리적 지상국 대신 **논리적인 지상 서비스 영역**이다. 단말 → KA-SAT 상향선은 위성 광대역 서비스 데이터 흐름을 명시한 것이다. 궤도 입력과 계산된 RF `link`는 없으므로 특정 접촉 시각은 검증하지 않는다.

## 입력과 실제 계산 결과

- Entry: `customer_device`. 공격자 초기 장비·자격: 없음. 고객 장비 침해 경위는 미상.
- 목표 요소: `subscriber_terminal`.
- 역사적 GT 목표: 폐기된 `IMP-0003` Denial. v2 질의 목표: `IMP-0011` Command and Data Flow Manipulation. 단말 데이터 흐름 가용성 손실을 시험하는 **사례별 유추**이며 같은 TECH라는 주장은 아니다. 대량 트래픽으로 서버 자원을 소진하는 별도 가지에는 `IMP-0013` 검토가 필요하다.
- 분석 시각: 2022-02-24 03:02~04:15 UTC. 궤도/접촉 계산 입력: 없음.
- 현재 생성된 `static.P`: [46개 입력·계산 사실](../outputs/01a230a3-292e-7120-9d10-c47b92441870/c1s_flood_to_impact_review/static.P). DHCP 요청·응답 경로, 위성 상향 데이터 흐름, Entry를 포함한다. `groundRole`과 계산된 RF `link`는 없다.
- XSB에서 `initialAccess(provider_network,user_segment)` → `flooding(provider_network,dhcp_server)` → `impact(subscriber_terminal,'IMP-0011')`이 도출된다. IMP 규칙은 별도 접속 중단 helper 없이 DHCP 서버의 접속 판정 응답 경로와 위성 상향 데이터 흐름을 확인한다. 단말의 `data_forward`는 IA의 요청 경로 계산에 필요하므로 IMP에서 다시 요구하지 않는다. 이는 공격 그래프의 **가능한 영향 가지**이며 실제 전송량·임계값·정확한 RF 접촉 시각을 검증했다는 뜻은 아니다. [프로젝트 입력 XSB 검사](../outputs/01a230a3-292e-7120-9d10-c47b92441870/c1s_flood_to_impact_review/verification.json)에서 정상 경로와 네 가지 필수 조건 제거 사례를 모두 통과했다. 웹 분석 API에서도 같은 46개 사실로 목표 도달(`reachable=true`, 노드 22개·간선 30개)을 확인했다. 전체 v2 의미 검사도 70개 사례, 247개 확인을 통과했다.

## GT와 대조

`gt.txt`는 **IA-0009.03 → EX-0013.01 → IMP-0003**을 순차 필수 관계로 기록한다. 사건 논문의 16쪽 표는 손상된 고객 장비가 DHCP 패킷 출발점, 유효 DHCP 트래픽이 단말 접속 차단 수단, Denial이 영향이라고 대응시킨다.

| GT 단계 | 현행 규칙 검증 | 최초 또는 후속 단절 이유 |
|---|---|---|
| IA-0009.03 | 추가 가지 도출 | V2-0581은 사용자 영역 Entry에서 나온 `user_request`가 중계 경로를 거쳐 지상 제어 입력 서비스에 도달하는지 확인하고 `initialAccess(GroundDomain,user_segment)`를 낸다. C1-S에서는 고객 장비 → 단말 → relay → DHCP 서버로 결합된다. 기존 V2-0156 위성 tasking 가지는 그대로다. |
| EX-0013 | 상위 기법의 지상 가지 도출 | V2-0582는 IA 결과와 동일 지상 영역의 제어 입력 서비스로 가는 사용자 요청 경로를 결합해 기존 `flooding/2`를 재사용한다. `flooding(provider_network,dhcp_server)`는 공격 그래프의 가능한 반복 요청 단계이며 실제 전송량·처리 한계 초과·서비스 거부를 관측 사실로 확정하지 않는다. 위성 영향 규칙은 `asset(Sat,satellite)`를 추가로 요구한다. |
| EX-0013.01 | 현행 SPARTA 하위 기법으로는 미도출 | V2-0449와 V2-0282는 위성으로 전달되는 정상 명령, RF 링크와 위성 통신 모듈을 요구한다. C1-S의 DHCP 요청에는 그런 사실이 없다. 논문의 사례 대응표에는 EX-0013.01로 표기돼 있으므로 그 역사적 분류는 프로젝트 주석으로 보존한다. |
| IMP-0003 | 현행 목표에서 제외 | SPARTA가 폐기한 기법이다. 현행 IMP-0011에 대해서는 V2-0583이 `flooding/2`와 가입자 접속 판정 응답 경로, 위성 상향 데이터 흐름을 결합한다. 이는 역사적 IMP-0003과의 동의어 매핑이 아니다. |

추가로 [현행 SPARTA IA-0009.03](https://sparta.aerospace.org/technique/IA-0009/03/)은 사용자 tasking 주입뿐 아니라 사용자 평면 메시지가 게이트웨이를 거쳐 제어·관리 영역에 들어가는 경로와 데이터 산출물 경로도 설명한다. V2-0581은 이 중 지상 제어 입력 경로를 모델링한다. DHCP 서버를 네트워크 접속을 결정하는 제어 입력 서비스로 본 것은 **중간 확신도의 모델링 판단**이며, 위성 명령망까지 접근했다는 뜻은 아니다. `entryPoint` 역시 사용자 도메인의 실제 침해를 단독으로 입증하지 않는다. [현행 SPARTA EX-0013](https://sparta.aerospace.org/technique/EX-0013/)은 통신 또는 처리 경로의 포화를 일반적으로 설명하므로 DHCP 요청을 반복해 지상 처리 경로를 압박하는 시도에 적용했다. 반면 [EX-0013.01](https://sparta.aerospace.org/technique/EX-0013/01/) 설명은 **우주선의 정상 원격명령이나 버스 메시지에 의한 포화**를 중심으로 한다. Slowik의 16쪽 사례 대응표는 유효 DHCP 트래픽을 그 ID에 매핑하지만, 두 문구가 동일한 메커니즘을 기술하는 것은 아니다. 따라서 빈 위성/지상국/명령 설정을 채워 현재 규칙을 억지로 통과시키면 이 DFD의 사건 의미가 달라진다.

## 현재 결론

현재 프로젝트에서는 **IA-0009.03 → EX-0013 → IMP-0011**의 가능한 공격 그래프가 만들어진다. EX-0013의 `flooding/2`가 공격 방법이고, IMP-0011 규칙이 가입자 접속 판정 응답 경로와 위성 상향 데이터 흐름을 확인한다. `flooding`의 지상 서비스 가지를 위성 수신기 포화로 취급하지 않는다. 논문의 역사적 **IA-0009.03 → EX-0013.01 → IMP-0003**과 기술 번호가 동일한 체인이라는 뜻은 아니다. 고객 장비의 실제 침해 방법, 정상 인증의 구체적 자격, 서버의 NAK 결과는 시작 사실로 추가하지 않았다. 위성 자체에 장애가 생긴 것도 아니다. IMP-0011 매핑은 단말의 서비스 상실이 **우주선으로 향하는 사용자 데이터 흐름의 가용성**을 바꾸는 것으로 해석한 M 등급 가지이며 정확한 RF 접촉 검증은 미완이다.
