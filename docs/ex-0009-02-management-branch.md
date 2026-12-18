# EX-0009.01에서 EX-0009.02로 이어지는 관리 서비스 가지

## SPARTA가 허용하는 범위

- [EX-0009.01](https://sparta.aerospace.org/technique/EX-0009/01/)은 비행 소프트웨어 결함의 이용 결과로 코드 실행과 분리된 영역에 대한 연쇄 효과를 설명한다.
- [EX-0009.02](https://sparta.aerospace.org/technique/EX-0009/02/)는 OS 계층의 잘못 설정된 셸·관리 콘솔을 통해 명령 해석기 또는 특권 시스템 호출에 도달하는 경로를 설명한다.
- 따라서 앞 단계의 코드 실행 **만으로** OS 실행을 도출하지 않는다. 앱에서 OS 관리 서비스로 전달되는 명령과 그 서비스의 실행 기능이 추가로 필요하다. 이 규칙은 EX-0009.02의 가능한 가지 하나이며, 두 기법의 보편적 선후 관계를 주장하지 않는다.

**전체 연결 판단: M.** SPARTA는 두 기술의 직접적인 순서를 명시하지 않는다. EX-0009.01의 코드 실행 결과와 EX-0009.02의 OS 관리 인터페이스 경로를, 아래의 추가 조건이 모두 충족될 때 연결한 해석이다.

## 규칙의 최소 전제와 입력 출처

| 전제 | 필요한 이유 | 출처와 신뢰도 |
| --- | --- | --- |
| `codeExecutionAt(Sat, App)` | 앞 기법이 실제로 실행한 앱의 ID를 보존한다. 위성 단위 `codeExecution(Sat, flight_software)`만 사용하면 다른 앱의 흐름과 잘못 결합된다. | EX-0009.01 결과; H. 새 **도출 predicate**이며 `static.P` 입력이 아니다. |
| `flow(CommandFlow, App, Service)` 및 `carries(CommandFlow, command)` | 그 앱에서 관리 서비스로 명령이 전달된다. | DFD의 기존 흐름·내용 predicate; H. |
| `flowProtection(CommandFlow, partition_isolation, not_used)` | 분리된 앱의 명령이 서비스에 도달할 수 있는 가지로 한정한다. | 기존 흐름 속성; H. C3에는 [Aerospace의 버스 분리 부재 설명](https://medium.com/the-aerospace-corporation/hacking-an-on-orbit-satellite-an-analysis-of-the-cysat-2023-demo-ae241e5b8ee5)이 근거다. |
| `componentOf(Service, Sat)` 및 `role(Service, operating_system)` | 결과를 같은 위성의 OS 관리 서비스에 귀속한다. | DFD 소속·기존 역할값; H. |
| `func(Service, management_payload_execution)` | 수신한 관리 명령이 서비스에서 실행 가능한 동작이어야 한다. | 기존 기능값; M. [Thales 발표 자료 PDF 22쪽](https://9332937.fs1.hubspotusercontent-na1.net/hubfs/9332937/Hack%20CYSAT%20Thal%C3%A8s.pdf?_hsmi=258058261#page=22)은 `space-shell-root`가 수신 명령을 root로 실행한다고 설명한다. 다른 위성에는 같은 기능의 근거가 있어야 선택한다. |

`codeExecutionAt/2` 하나만 새로 추가했다. 이전 EX-0009.01 규칙 세 개가 이 결과를 내고, 한 줄짜리 helper가 기존의 위성 단위 `codeExecution(Sat, flight_software)` 결론을 보존한다. 다른 predicate 이름과 인자값은 모두 기존 것을 사용한다. EX-0009.02 규칙에는 EX-0009.01의 입력 조건을 반복하지 않았다.

## 검증 범위

`tests/verify_c3_ex000902.py`는 C3 프로젝트에서 생성한 `static.P`와 이름이 다른 임의 위성 사례를 XSB로 검사한다. 관리 기능·OS 역할·명령 내용·버스 분리·흐름·같은 위성 소속·선행 앱 실행 중 하나가 빠지면 이 가지는 도출되지 않는다. 침해된 앱과 흐름을 가진 앱이 다를 때도 도출되지 않는다. 이 검증은 EX-0009.02까지의 규칙 연결이며 C3 전체 IMP 도달의 증거는 아니다.
