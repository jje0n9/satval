# 새 SPARTA 공격 그래프의 최종 `static.P` 입력 계약

> **이전 설계 초안.** 아래 predicate 예시는 구현 사양이 아니다. 전체 primitive의 최신 판정은 [SPARTA primitive 전수 검토](sparta-primitive-audit.md), 공격 흐름과 화면 입력은 [공격 흐름과 static.P 확정 계약](sparta-graph-static-final.md)을 따른다.

## 생성 순서

사용자는 **시스템 설정**에서 DFD 요소·데이터 흐름·위성별 속성과 보안 정책을 고르고, **시나리오 설정**에서 공격자 자산·Entry·공격 대상·IMP 목표·분석 시점을 고른다. 생성기는 두 설정과 궤도·시간·RF 계산 결과를 **하나의 최종 `static.P`**로 합친다. 새 룰은 이 최종 파일과 선행 룰의 결과만 읽는다.

현행 프로그램은 `satval_project/exchange.py`가 시스템의 `static.P`를 만들고 `satval_web/physical.py`가 시나리오를 더해 `input.P`의 `linkCapable` 등을 계산한다. **이것은 현재 구현 상태**다. 새 모델에서는 이 계산 결과를 최종 `static.P`에 병합하는 생성 단계가 추가되어야 한다. 파일명만 바꾸는 것으로 완료됐다고 판단하지 않는다.

## 최종 `static.P`에 넣는 사실

| UI/계산 출처 | 예시 ground fact | 선택 또는 계산 기준 |
| --- | --- | --- |
| DFD 요소·소속 | `satellite(sat_a).`, `componentOf(radio_a,sat_a).`, `role(radio_a,com).`, `func(radio_a,telemetry).` | 스텐실과 고정 객체 ID. 표시 이름을 룰 인자로 쓰지 않는다. `role/2`·`func/2`는 새 내보내기 사양이다. |
| DFD 데이터 흐름 | `dfdFlow(uplink_a,gs_tx_a,radio_rx_a).`, `carries(uplink_a,command).` | 화살표의 고정 ID·방향·시작·끝 요소와 데이터 종류를 저장한다. 선의 존재가 곧 `netAccess`나 파일 권한은 아니다. |
| 위성별 모드 | `operatingMode(sat_a,operational).` | `pre_launch`, `operational`, `safe` 중 위성마다 선택. 공격 결과로 나중에 Safe에 진입한 상태와 구분한다. |
| 요소·보안 속성 | `func(cdh_a,data_export).`, `commandInvocable(cdh_a,data_export).`, `allowedMode(cdh_a,data_export,operational).`, `commandAuthentication(uplink_a,on).` | 기능 존재는 스텐실 기본 기능 또는 요소별 선택값에서, 명령 호출 가능 여부·허용 모드는 그 기능에서 고른다. 명령 경로는 `dfdFlow`의 방향과 `carries(...,command)`에서 자동 찾는다. 재전송 방지 유무·방식은 공격 그래프의 기본 UI 입력에서 제외한다. |
| 데이터 내용 보호 | `contentEncryption(uplink_a,on).` | 해당 DFD 흐름의 내용 암호화 여부. 평문 명령 내용 판독 결과를 구분할 때만 룰이 사용한다. 온전한 패킷의 바이트 재전송에는 공통 필수조건이 아니다. |
| 자료와 권한 정책 | `artifactExists(doc_a,vendor_a,design).`, `publicReadable(doc_a).`, `localFileProtection(store_a,operator,read,path_a).` | 자료의 존재/공개 범위, 공격자의 실제 열람, 사본 보유를 다른 상태로 둔다. |
| 공격자 장비 | `componentOf(tx_a,att_a).`, `hasRFTransmitter(tx_a).`, `equipmentCapability(jam_a,jammer).` | 장비 소유, 송신·수신, 재밍, PNT 스푸핑, 측면 채널 센서, 레이저/HPM, 물리 자산을 각각 선택한다. 송신기만으로 재밍이나 스푸핑 능력을 인정하지 않는다. |
| 조건부 열 측면 채널 | `sensorCapability(ir_a,thermal).`, `authProcessorFor(crypto_a,uplink_a).`, `thermalObservationPossible(ir_a,crypto_a,window_1).` | 기존 DFD 요소에서 인증 처리 주체와 담당 명령 흐름을 고르고, 시나리오의 계측 위치·관측 창·실제 열 노출을 결합해 관측 가능성을 계산한다. 단순히 위성 가까이 있다는 사실은 내부 칩 열 관측을 뜻하지 않는다. 이 선택·계산기는 새 UI/최종 `static.P`의 설계 계약이며 현행 구현 완료를 뜻하지 않는다. |
| Entry·대상·목표 | `attackerLocated(entry_a).`, `attackTarget(sat_a).`, `attackGoal('IMP-0011').` | Entry/대상/목표를 구분한다. `attackGoal`은 질의 대상이지 이미 달성된 결과가 아니다. |
| 계산된 RF·ISL·지상 연결 | `linkCapable(tx_a,radio_a,uplink,window_1).`, `islReachable(sat_a,sat_b,window_1).`, `networkReachable(entry_a,gs_a,service_1).` | DFD 끝점·방향·시간·궤도·지향·네트워크 정책을 시스템과 시나리오에서 합쳐 계산하고 **최종 `static.P`**에 쓴다. 연결 가능성과 명령 수락/제어 권한은 별개다. |

UI의 모든 값은 **유한한 선택지나 기존 DFD 객체 참조**로 입력한다. 사용자가 Prolog 문장을 직접 쓰는 입력을 새 사양의 성공으로 세지 않는다. 공개 자료, 취약점, 명령, 역할의 카탈로그에는 대상 ID와 코드가 있어야 다른 룰의 인자와 매칭된다.

## 최종 `static.P`에서 도출하는 상태

`canRead`, `protectedRead`, `canWrite`, `netAccess`, `execCode`, `groundCommandAccess`, `attackerRfCommandAccess`, `canSubmitCommand`, `operationAccess`, `controlledAsset`, `observableSignal`, `capturedBusFrame`, `capturedCompleteCommand`, `replayedCommandAccepted`, `knownCommandEffect` 같은 상태는 **공통 MulVAL 형식 규칙** 또는 선행 SPARTA TECH 결과로 만든다. 예를 들어 지상국이 DFD에 있고 네트워크로 도달 가능하다는 사실만으로 공격자가 그 지상국에 침입한 것은 아니다. 도달성에 해당 서비스의 취약점과 도구, 또는 유효 자격과 정책을 결합해 접근 결과를 만든다. 공개 자료의 열람 절로 비공개 명령 이력의 `protectedRead`를 우회할 수 없다.

`EX-0013.02`의 실제 수신기 과부하, 명령 사본의 실제 확보, 위성의 명령 수락, 안전 모드 전환, IMP 효과도 시작 fact로 넣지 않는다. 각 기법/공통 규칙의 **결과 분기**로 둔다. 같은 위성·명령·자료 여부는 공유 변수와 ID 일치로 검사한다.

### AND/OR 출처 예

`EX-0001.01` 명령 재전송 시도에는 다음 1~3의 입력을 확인한다. 4는 시도 뒤에 발생할 수 있는 **수락·재실행 결과 분기**이며 `EXF-0001`의 데이터 재송신 경로에서 요구한다.

1. **완전한 기존 명령 사본:** `EXF-0007`에서 전체 명령 이력을 확보하거나, `EXF-0003.01`/`REC-0005.01`에서 충분한 상향 패킷을 확보하거나, 다른 근거 있는 사본 결과를 얻는다. 하향링크의 단순 에코·메타데이터는 충분하지 않다. 이 단계의 결과는 `capturedCompleteCommand`이며 아직 수락 가능성을 뜻하지 않는다.
2. **전달 경로:** 공격자 송신기와 호환 파형 및 계산된 상향 링크 **또는** 해당 임무의 침해 지상 명령 경로. 완전한 인증 PDU를 그대로 재전송하는 절에는 공격자의 키 보유를 항상 요구하지 않는다.
3. **대상 기능과 모드:** 재전송할 명령에 대응하는 기능이 존재하고 그 기능의 허용 모드와 대상 위성의 현재 모드가 맞아야 해당 기능의 재실행 경로가 성립한다. 시도 자체와 기능 재실행을 같은 결과로 표시하지 않는다.
4. **조건부 수락·재실행 결과:** [EX-0001.01](https://sparta.aerospace.org/technique/EX-0001/01/)은 시점·카운터·모드 조건이 맞으면 재전송한 명령이 같은 효과를 낼 수 있다고 설명한다. 따라서 `EX-0001.01` 시도만으로 `replayedCommandAccepted`를 도출하지 않고, 수락·재실행된 **결과 분기**에서만 만든다. `EXF-0001`에는 이 결과와 명령으로 호출 가능한 `data_export` 기능, 확보한 명령이 그 기능을 호출한다는 근거, 실제 하향 데이터 수신이 모두 필요하다. 명령 효과 지식은 절차 이력 또는 명령 사전 확보 결과에서 생산한다. 기본 텔레메트리 송신만으로 재호출 가능한 데이터 내보내기 기능을 가정하지 않는다.

명령 **인증**은 명령의 출처·무결성 검증, **재전송 방지**는 이전에 유효했던 동일 패킷의 재처리 거부, **암호화**는 내용의 비밀 보호다. 재전송 방지 유무·방식은 [SPARTA CM0033](https://sparta.aerospace.org/countermeasures/SPARTA)의 방어 수단 평가에서 다룰 수 있지만, 이 공격 그래프의 `static.P`에는 넣지 않는다. 암호화는 DFD 흐름에 별도 선택값으로 남긴다. [EXF-0003.01](https://sparta.aerospace.org/technique/EXF-0003/01/)처럼 평문 명령 내용을 얻는 결과 분기는 암호화 여부로 갈리지만, 온전한 패킷 재전송의 공통 필수조건으로 암호화 Off를 요구하지 않는다.

한 그룹 안의 대안은 별도 룰 절이다. `EXF-0001`의 성공 분기에서는 1~3의 입력과 4의 실제 결과가 모두 필요하다. 재전송 시도만 성립한 경로를 데이터 유출 성공으로 표시하지 않는다.

현재 편집기의 탑재 기능 선택지는 `data_export`, `relay`, `fault_response`, `tasking`, `pointing` 다섯 가지다. 이는 전체 명령 목록이 아니라 기능 분류다. [EXF-0001](https://sparta.aerospace.org/technique/EXF-0001/)이 예시로 드는 레코더 재생·탑재체 자료 덤프·상태 스냅샷·파일 목록 전송은 현재 후속 조건이 서로 구분하지 않으므로 `data_export`로 묶는다. 기능 선택과 별개로 **명령으로 재호출 가능한지**를 확인한다.

`RD-0005.04`의 재머 확보 분기에서 `EX-0013.02`의 **RF 잡음** 분기로 가는 경우에는 공격자 재밍 장비·송신기·대상 수신기·계산된 상향 링크를 요구한다. 원문은 RF 잡음과 비정상 프레임을 각각 허용하므로 “정상 프리앰블을 가진 비정상 프레임 제작”을 이 경로의 필수조건으로 두지 않는다. [RD-0005.04](https://sparta.aerospace.org/technique/RD-0005/04/) · [EX-0013.02](https://sparta.aerospace.org/technique/EX-0013/02/)

### 열 영상 결과와 출처 위장의 조건부 연결

`EXF-0002.05 → DE-0004`는 모든 열 영상 결과에서 성립하지 않는다. 열 패턴이나 막연한 중요 정보만 얻은 결과는 위장 권한이 아니다. 위의 같은 명령 흐름을 담당하는 프로세서에서 **유효한 인증 자료를 실제로 복원한 결과 분기**만 `DE-0004`의 승인 출처 위장으로 연결한다. [EXF-0002.05](https://sparta.aerospace.org/technique/EXF-0002/05/) 자체는 키를 특정하지 않으므로 연결 근거는 **L**이다. [EXF-0002](https://sparta.aerospace.org/technique/EXF-0002/)는 열 지문과 키 사용의 상관을, [EXF-0005](https://sparta.aerospace.org/technique/EXF-0005/)와 [EX-0015](https://sparta.aerospace.org/technique/EX-0015/)는 근접 IR/열 측면 채널에서 키 자료 복원이 가능한 분기를 설명한다. 실제로 복원한 자료는 [RD-0003.02](https://sparta.aerospace.org/technique/RD-0003/02/)의 키 보유 결과와 같은 상태로 재사용하고, RD 기법을 별도의 침해 단계로 중복하지 않는다. `DE-0004`에는 그 흐름에 명령을 제출할 경로와 형식·수락 조건도 필요하다. [DE-0004](https://sparta.aerospace.org/technique/DE-0004/)의 다른 위장 수단에는 열 영상 선행이 필요하지 않다.

## 출처 완결성 검사

모든 공격 그래프 노드의 본문 원자는 아래 중 하나로 끝나야 한다.

1. 최종 `static.P`의 UI 선택 fact. 선택 컨트롤, 허용 값, 객체 ID, 실제 내보내기 predicate를 기록한다.
2. 최종 `static.P`의 계산 fact. 시스템·시나리오 입력과 계산 방법, 시간·방향·대상 ID를 기록한다.
3. 선행 SPARTA TECH의 특정 결과 분기. 앞 기법의 원문 문장과 뒤 기법의 필요 상태를 둘 다 적는다.
4. 공통 MulVAL 형식 규칙의 결론. 그 규칙의 모든 AND 입력과 OR 대안도 위 1~3으로 재귀 추적한다.

어느 출처도 설계할 수 없는 조건은 경로에 남기지 않는다. 현행 UI에 아직 구현되지 않은 선택값은 **설계상 출처와 구현 상태**를 따로 표시한다. `H/M/L`은 원문 인과 관계의 확실성이고, 현행 앱에서 실행 가능한지의 판정이 아니다.

전체 선택값·공통 규칙·305개 연결의 출처 매핑은 [SPARTA IMP 공격 그래프 검증 정리본.xlsx](../outputs/01a230a3-292e-7120-9d10-c47b92441870/SPARTA%20IMP%20공격%20그래프%20검증%20정리본.xlsx)의 `static.P 입력 계약`, `공통 규칙`, `연결 검토`, `말단 출처` 시트에 기록한다.
