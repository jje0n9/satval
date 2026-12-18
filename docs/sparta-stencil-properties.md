# SATVAL 스텐실 속성 검토

**Mode는 위성마다, 같은 시나리오 안에서도 시점마다 하나씩 선택한다.** 같은 시점에 위성 A는 Safe, 위성 B는 Operational일 수 있다. A의 통신 모듈과 탑재체에서 위성 모드를 확인하면 둘 다 A의 Safe를 읽는다. 한 요소에서 모드를 다시 선택하거나 다른 위성의 값을 물려받는 일은 없다.

**기존 24개는 해당 사례에서 전제조건의 일부로 사용할 수 있다.** 예를 들어 02번은 행위 시점의 상태를, 07번은 감시 타이머의 존재를 확인한다. 기존 값만으로 구별되지 않는 차이도 확인했다. 56~60번은 추가 전제조건 후보이고, 61번은 영향받는 기록의 범위를 판단하는 관계다. 종전 55행의 판정과 번호는 유지했다. [누락 후보와 설계 반례](#crosscheck) · [SPARTA 목록](https://sparta.aerospace.org/technique/SPARTA) · [SPACE.tb7 판본](https://github.com/Hanjan-inSANE/MS-TMT-Space-Template/blob/c678dbfc34b14b46a0ca706a576df2fa0da6f36a/SPACE.tb7) · [규칙 작성 절차](satval-rule-authoring-process.md)

| 기존 24개에 대한 판단 | 번호 | 규칙·화면 설계에 반영할 사항 |
| --- | --- | --- |
| **시점 상태 2개** | 02, 50 | 해당 사례의 행위가 일어나는 시점에 상태가 맞아야 한다. 02는 위성별 Mode를 참조한다. 50은 접속 시점의 관계를 확인한다. |
| **대상·관계 15개** | 06, 07, 11, 12, 15, 16, 18, 26, 27, 28, 30, 34, 45, 51, 53 | 관련 역할·기능·관계는 해당 사례의 대상 범위를 정한다. 규칙은 이미 모델에 표현된 사실을 참조할 수 있다. 요소마다 같은 사실을 별도 On/Off로 입력받을 근거는 없다. |
| **사례 한정 7개** | 13, 14, 17, 20, 21, 37, 49 | 특정 구현, 자료 또는 경로를 구분할 때만 해당 속성을 쓴다. 하나가 없다고 상위 기법 또는 해당 ID의 다른 서술까지 제외하지 않는다. |

기존에 제외한 31개 중 **26개는 제외 유지**, **10·32·38·44·48은 특정 사례에서 기존 정보만 활용**한다. 38번의 시간원 의존성은 특히 **어느 기능에 영향이 미치는지**를 설명하는 값이다. 55개 후보에 대한 판정은 각 행에 인용한 현행 Description을 기준으로 한다. 폐기 표시된 기법은 속성이나 규칙의 근거에서 제외한다. 이 표는 현행 기법 220개의 모든 전제조건을 전수 확정한 목록이 아니다.

## 세 가지 채택 기준

1. **규칙의 전제조건인가?** Description에 적힌 대상·기능·시나리오 상태가 없으면 **그 문장이 설명하는 사례**가 성립하지 않아야 한다. 원문이 명시적으로 구분한 여러 사례 중 하나에만 필요하면 적용 범위를 표시한다. 관찰 가능한 징후, 발생한 결과, 흔한 구현, 정찰 시 수집할 수 있는 정보라는 이유만으로는 채택하지 않는다. 긍정값 하나는 전제 하나를 설명할 뿐 해당 기법의 성립을 확정하지 않는다.
2. **사용자가 UI에서 결정하고 확인할 수 있는가?** 설계자가 문서로 확인한 사실, 모델에 배치한 요소·흐름, 사용자가 시나리오의 특정 시점에 명시적으로 가정한 상태만 입력한다. 현재 장비의 실측 상태는 설계자가 선택한 값으로 확정할 수 없다. 화면에는 선택한 값과 그것이 적용되는 요소 또는 시점을 함께 표시한다.
3. **자유 입력 없이 선택 가능한가?** 아래에서 정의한 고정 선택지 또는 기존 DFD 객체 ID만 허용한다. 필드명, 표시 이름, 사전·테이블 이름, 사용자가 작성한 메모는 규칙 비교에 사용하지 않는다. 데이터 사전이나 일정에 전용 ID가 없는 경우 사용자가 이름을 대신 적는 절차도 두지 않는다.

## 입력 방식

| 표의 표기 | 사용자가 고를 수 있는 값 | 규칙이 읽을 값 |
| --- | --- | --- |
| 3값 | 예 / 아니오 / 미확인 | 필드별 고정 선택 코드. 미확인은 긍정·부정 어느 쪽의 근거도 되지 않는다. |
| 단일 | 해당 행에 열거한 값 중 하나 | 선택지의 고정 코드. 시점별 상태는 해당 시나리오의 기존 시점에 귀속한다. |
| 참조 | 해당 행에 지정된 유형의 기존 요소·흐름을 하나 이상 선택 / 없음 / 미확인 | 선택한 객체의 ID 집합 또는 없음·미확인 코드. 선택 목록에 대상이 없다는 이유로 ‘없음’을 자동 지정하지 않는다. |

모든 입력의 초기값은 **미확인**이다. 참조에서 ‘없음’과 ‘미확인’은 개별 객체 선택과 동시에 고를 수 없다. 같은 대상을 이름만 바꾸거나 같은 이름의 요소가 둘 있어도 ID로 구별한다. 사용자가 바꿀 수 있는 스텐실 표시 이름에는 이 제한이 적용되지 않는다.

<a id="property-panel-preview"></a>

## 화면에서 모드를 지정하고 속성을 확인하는 방법

| 선택한 대상 | 오른쪽 속성 패널 | 값의 범위 |
| --- | --- | --- |
| 시점 1 → 위성 A 영역 | **위성 운용 모드**　○ Pre-launch　○ Operational　● Safe | 위성 A · 이 시나리오 · 시점 1 |
| 같은 시점 → A의 통신 모듈 | **소속 위성 모드**　A · Safe (읽기 전용). 장치 역할이 정해지지 않은 예에서 **SDR 사용**　예 / 아니오 / 미확인 | 모드는 A에서 읽는다. SDR은 이 모듈의 설계값으로, 시점이 바뀌어도 유지된다. |
| 같은 시점 → 위성 B 영역 | **위성 운용 모드**　○ Pre-launch　● Operational　○ Safe | 위성 B · 같은 시나리오 · 시점 1. A의 값과 독립적이다. |
| 시점 2 → 위성 A 영역 | **위성 운용 모드**　○ Pre-launch　○ Operational　○ Safe　· 미선택 | A의 시점 2에 값을 아직 지정하지 않은 예다. 미선택은 미확인이며 네 번째 모드는 아니다. |
| A의 ‘주 업링크’ 선 | **명령 전달 여부**　예 / 아니오 / 미확인 | 해당 흐름의 설계값. 방향과 양 끝점은 그려진 DFD에서 확인한다. |
| A의 통신 모듈 → 예비 RF 수신 경로 | **대상 선택**　A의 통신 모듈에 들어오는 기존 RF 흐름 / 없음 / 미확인 | 모듈과 선택한 흐름의 관계. 흐름이 목록에 보이지 않는 것만으로 ‘없음’이 되지 않는다. |

선택한 요소에서는 표시 이름을 편집하고 기본 기능을 읽을 수 있다. 속성의 ‘근거’를 펼치면 아래 표의 해당 행과 동일한 technique, Description 구절, 문장 위치를 본다. 앞선 화면 시안은 종전 24개를 배치한 예시다. 아래 표가 이번 검토에서 제안하는 질문과 위치다.

**Mode가 말해 주는 범위.** EX-0011은 같은 문장에서 Safe 상태와 달라진 보호 동작을 함께 언급한다. Safe 선택은 첫 번째 사실만 확인한다. A가 Safe여도 개별 탑재체의 실행 여부, 특정 보호 기능의 해제 여부, 다른 위성의 상태는 각각 별도 사실이다. Pre-launch와 Operational은 사용자가 정한 모델 선택값이다. EX-0011은 두 값에 각각 다른 공격을 대응시키는 근거를 제공하지 않는다. 정확한 구절은 아래 02번에 있다.

<a id="necessity-review"></a>

## 판정 방법

먼저 규칙이 표현할 **주장과 시점**을 정한다. “이 위성에 해당 대상이 있다”, “이 시점의 상태가 설명과 맞는다”, “특정 영향이 이 기능에서 관찰된다”는 서로 다른 주장이다. 대상 존재는 규칙에서 참조할 수 있는 필요조건이지만, 그것만 확인하고 공격 가능이나 발생을 표시할 수는 없다.

1. **원문이 다루는 다른 경우까지 읽는다.** 속성값을 ‘아니오’로 바꾸어도 같은 Description의 다른 경우가 남으면, 그 값으로 technique 전체를 제외하지 않는다. ‘유사한 효과’라는 설명만 있을 때는 두 사례의 전제조건을 동일시하지 않는다.
2. **사실을 시간과 대상에 귀속한다.** 위성 전체, 지상 절차, 개별 요소, 데이터 흐름을 구별한다. 행위가 일어나는 순간 필요한 상태가 시나리오 시작 때부터 있어야 한다고 가정하지 않는다.
3. **같은 사실을 두 번 묻지 않는다.** 유형·기존 속성·DFD 관계·시나리오 이벤트가 충분하면 그대로 읽는다. 도형이나 선이 생략됐으면 미확인이다. 사용자가 해당 설계 범위에 실제로 없다고 확인한 경우에만 ‘없음’으로 판정한다.
4. **선택식 입력은 남는 차이를 구분할 때 둔다.** 같은 DFD를 가진 두 설계가 그 사실 하나 때문에 해당 사례의 범위 안팎으로 갈리고, 설계자가 문서나 시나리오 가정으로 답할 수 있을 때 선택값을 제안한다. 고정 전에는 ‘해당 사실 확인 / 해당 사례 범위 밖 / 미확인’까지만 구분한다.

원본 템플릿에는 `Out of bands`, `Carries command`, `Removable storage`가 이미 있다. 고장 관리 필드의 실제 이름은 `Implements or uses a fault management mechanism`이므로 ‘예’만으로 이 요소가 FDIR을 구현하는지 사용하는지 구분할 수 없다. [MS-TMT 원본](https://github.com/Hanjan-inSANE/MS-TMT-Space-Template/blob/c678dbfc34b14b46a0ca706a576df2fa0da6f36a/SPACE.tb7)

## 기존에 남긴 24개

각 행의 판정은 **첫 열의 속성**이 무엇을 확인해 주는지 나타낸다. ‘대상·관계’에서도 그 대상의 존재는 사례에 필요할 수 있다. ‘사례 한정’에서는 표에 명시된 경우에만 그 입력을 읽는다. 원문이 뒷문장에서 다른 구현이나 적용 위치를 제시한 경우에는 두 위치를 함께 인용했다.

### 위성 상태와 고장 관리

| 번호 · 속성 · 판정 | SPARTA에서 검토할 사례와 필요성 | 별도 입력 필요 여부 | Description 근거 |
| --- | --- | --- | --- |
| 02 · **위성 운용 모드** · 시점 상태 | **Safe 기간에 보호 동작이 달라지는 사례**<br>원문은 해당 위성이 Safe이고 보호 동작도 달라진 기간을 명시한다. Operational인 같은 위성의 같은 시점은 이 사례 밖이다. Safe를 선택해도 두 번째 사실까지 확인되지는 않는다. | 합의한 위성 × 시나리오 × 시점의 Mode를 한 번만 선택한다. 세 선택값 가운데 이 문장이 요구하는 값은 Safe다. | “when the vehicle is in safe-mode and operating with altered guardrails” [EX-0011 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0011/) |
| 06 · **고장 관리(FDIR) 기능** · 대상·관계 | **FDIR의 고장 감지·대응 동작 변경**<br>필요한 것은 관련 범위의 FDIR 기능이다. 고장 감시·대응을 여러 장치가 나눠 맡을 수 있어 단일 담당 프로세스 지정은 필수가 아니다. 상태 보고를 받는 프로세스를 담당자로 간주할 수도 없다. | 원본 템플릿의 고장 관리 값은 구현과 사용을 한 질문으로 묶는다. 그 값만으로 담당자를 결정하지 않는다. 필요한 경우에만 기존 요소의 기능 역할을 확인한다. | “alters fault detection, isolation, and recovery (FDIR)” [DE-0001 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0001/)<br>“Targets include watchdogs and heartbeat monitors” [DE-0001 · 1문단 2문장](https://sparta.aerospace.org/technique/DE-0001/) |
| 07 · **감시 타이머(WDT) 존재** · 대상·관계 | **WDT 감시 동작 변경**<br>WDT를 다루는 하위 기법이므로 그 타이머가 있어야 한다. 독립 하드웨어가 여러 프로세스를 감시할 수 있어 각 프로세스의 ‘WDT 구현 = 예’는 필요하지 않다. | 이미 표현한 타이머나 감시 관계를 읽는다. 생략된 설계에서는 해당 범위의 WDT 존재만 선택할 수 있다. | “Watchdogs supervise liveness” [EX-0012.11 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0012/11/)<br>“hardware WDTs” [EX-0012.11 · 1문단 3문장](https://sparta.aerospace.org/technique/EX-0012/11/) |

### 통신과 데이터 흐름

| 번호 · 속성 · 판정 | SPARTA에서 검토할 사례와 필요성 | 별도 입력 필요 여부 | Description 근거 |
| --- | --- | --- | --- |
| 11 · **대역 외 통신 흐름** · 대상·관계 | **대역 외 채널을 통한 데이터 유출**<br>주 TT&C와 구별되는 대역 외 채널이 대상이다. 같은 주 경로를 예비 시간대에 재사용하는 설계에는 두 번째 채널이 생기지 않는다. | 해당 흐름에 기존 Out of bands가 지정돼 있으면 재사용한다. 예비 경로 지정만으로 대역 외라고 추정하지 않는다. | “secondary links, separate frequencies and hardware” [EXF-0004 · 1문단 1문장](https://sparta.aerospace.org/technique/EXF-0004/) |
| 12 · **예비 RF 수신 경로** · 대상·관계 | **예비 RF 수신 경로에 대한 비인가 접근**<br>대상은 해당 위성의 예비 RF 수신 경로다. 존재와 현재 활성은 다르다. 예비 기능을 같은 수신 모듈 안에서 구현한 설계에서는 별도 흐름이 그려지지 않을 수 있다. | 모듈에 이미 묶인 예비 수신 역할이나 흐름을 읽는다. 경로가 그려져 있을 때만 기존 흐름을 선택한다. 도식의 생략은 미확인이다. | “secondary (backup) RF receive path” [IA-0004.02 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0004/02/) |
| 13 · **명령 수신 활성 상태 전환 기능** · 사례 한정 | **명령 수신 활성 상태 변경**<br>수신기 자체를 끄는 경우에는 전환 기능이 필요하다. 같은 설명의 2문장은 주 경로를 무시하는 수신 구성을 별도로 든다. 수신기를 끄지 않아도 후자는 가능하다. | 수신기 전환을 다룰 때만 해당 기능을 확인한다. Off 전환 불가를 이 technique 전체의 제외 근거로 쓰지 않는다. | “receiver enable states (per-receiver, per-antenna, or per-band)” [DE-0003.03 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0003/03/)<br>“a configuration that ignores the primary path” [DE-0003.03 · 1문단 2문장](https://sparta.aerospace.org/technique/DE-0003/03/) |
| 14 · **수신 동기 상태 보고 기능** · 사례 한정 | **지상에 보고되는 수신 동기 상태 왜곡**<br>보고값 변경 사례에는 수신 동기 상태의 보고값이 필요하다. 같은 문장의 다른 예는 command-lock 시험을 이용한다. 시험에서 상태를 확인할 수 있다는 점만으로 지상에 상태를 보고하는 기능까지 요구할 수 없다. | 보고값을 다루는 사례에서만 수신 모듈의 보고 기능을 확인한다. 순간 동기 상태와 보고 경로를 공통 필드로 요구하지 않는다. | “Receivers advertise acquisition states” [DE-0003.05 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0003/05/)<br>“use command-lock tests” [DE-0003.05 · 1문단 2문장](https://sparta.aerospace.org/technique/DE-0003/05/)<br>“values that report lock status” [DE-0003.05 · 1문단 2문장](https://sparta.aerospace.org/technique/DE-0003/05/) |
| 15 · **소프트웨어 정의 무선(SDR) 사용** · 대상·관계 | **소프트웨어 정의 무선장치 침해**<br>무선장치가 SDR이라는 점이 대상 범위를 정한다. 원문은 지상 SDR 모뎀과 개발 단계도 다룬다. 탑재 통신 모듈에 SDR이 없어도 다른 범위의 SDR까지 제외되지 않는다. | 해당 무선장치의 기능 역할을 읽는다. 장치 유형으로 구별되지 않는 모델에서만 그 장치의 SDR 여부를 선택한다. | “SDR-based transceivers and payload radios” [IA-0002 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0002/)<br>“On the ground, compromised SDR modems” [IA-0002 · 1문단 5문장](https://sparta.aerospace.org/technique/IA-0002/) |
| 16 · **트랜스폰더 사용** · 대상·관계 | **트랜스폰더 중계 설정 변경에 따른 유출**<br>투명 중계형과 재생 중계형 어느 쪽이어도 트랜스폰더라는 대상은 존재한다. 단순 종단 송신기만 있는 지점에는 그 대상이 없다. | 중계 대상이 이미 식별된 경우 재질문하지 않는다. 일반 처리 도형이면 해당 요소의 트랜스폰더 역할만 선택할 수 있다. | “On bent-pipe or regenerative transponders” [EXF-0006.02 · 1문단 1문장](https://sparta.aerospace.org/technique/EXF-0006/02/) |
| 17 · **텔레메트리 전송 설정의 변경 방식** · 사례 한정 | **다운링크 설정 변경에 따른 텔레메트리 가시성 저하**<br>원문은 모드 전환과 관련 설정 변경을 대안으로 든다. 모드가 하나여도 설정만 바꿀 수 있다. 둘 중 어느 하나만 필수라거나, 두 방식을 모두 분류해야 한다는 근거는 없다. | 두 경우를 화면에서 구별할 필요가 있을 때만 방식을 선택한다. 선택안은 모드 전환만 / 관련 설정 변경만 / 둘 다 / 모두 고정 / 미확인이다. 정상 운영자의 변경 권한은 이 답으로 판단하지 않는다. | “By switching modes or editing the associated parameters (rates, filters, playback queues, index ranges)” [DE-0003.06 · 1문단 2문장](https://sparta.aerospace.org/technique/DE-0003/06/) |
| 18 · **주 TT&C와 분리된 탑재체 통신 흐름** · 대상·관계 | **주 TT&C와 분리된 탑재체 채널을 통한 유출**<br>원문이 사용하는 자원은 주 TT&C와 분리된 탑재체 채널이다. 탑재체 데이터가 흐른다는 사실만으로 분리는 확인되지 않는다. 하나의 탑재체가 그 채널을 독점할 필요도 없다. | 기존 흐름의 용도와 주 TT&C와의 관계를 재사용한다. 분리 여부가 모델에 없으면 미확인으로 둔다. | “communications separate from the primary TT&C” [EXF-0010 · 1문단 1문장](https://sparta.aerospace.org/technique/EXF-0010/) |
| 20 · **명령 전달 여부** · 사례 한정 | **지상→위성 명령 트래픽 노출**<br>지상→위성 명령 내용을 다루는 경우에는 해당 흐름에 명령 트래픽이 필요하다. 설명은 획득·거리측정 교환도 수집 대상으로 든다. 모든 관련 프레임이나 파일이 명령을 담아야 한다는 뜻으로 넓힐 수 없다. | 명령 사례에서 기존 Carries command와 방향을 확인한다. 획득·거리측정만 있는 별도 링크의 적용 여부는 이 값 하나로 단정하지 않는다. | “command traffic from ground to space” [EXF-0003.01 · 1문단 1문장](https://sparta.aerospace.org/technique/EXF-0003/01/)<br>“ranging/acquisition exchanges” [EXF-0003.01 · 1문단 2문장](https://sparta.aerospace.org/technique/EXF-0003/01/) |
| 21 · **해당 장비가 사용하는 이동식 매체** · 사례 한정 | **위성 또는 지원 장비가 사용하는 이동식 매체의 침해**<br>이동식 매체 사례에서는 해당 장비가 그 매체를 사용해야 한다. IA-0011은 주변기기도 함께 다룬다. 이동식 저장소가 없는 시스템에도 주변기기는 있을 수 있다. | 매체 사례에서만 기존 Removable storage와 사용 장비의 관계를 확인한다. | “peripherals and removable media that the spacecraft (or its support equipment) ingests” [IA-0011 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0011/) |

### 명령 처리·기록과 실행 정책

| 번호 · 속성 · 판정 | SPARTA에서 검토할 사례와 필요성 | 별도 입력 필요 여부 | Description 근거 |
| --- | --- | --- | --- |
| 26 · **수락 명령 집계 기능 존재** · 대상·관계 | **수락 명령 수에 대한 관제 가시성 왜곡**<br>대상은 수락 명령 카운터 또는 그 수치를 나타내는 보고값이다. 값이 0이어도 카운터는 존재한다. 텔레메트리가 카운터 값을 보고한다고 해서 같은 관제 요소가 직접 집계할 필요는 없다. | 카운터 정의 또는 그 카운터를 가리키는 텔레메트리에서 확인한다. 명령 처리 요소마다 별도 On/Off를 요구하지 않는다. | “tracks how many commands the spacecraft has accepted” [DE-0003.01 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0003/01/)<br>“telemetry field that reports the VCC” [DE-0003.01 · 1문단 3문장](https://sparta.aerospace.org/technique/DE-0003/01/) |
| 27 · **거부 명령 집계 기능 존재** · 대상·관계 | **거부 명령 수에 대한 관제 가시성 왜곡**<br>거부 명령을 집계하는 카운터와 그에 연관된 기록이 대상이다. 수락 수치만으로 거부 카운터는 확인되지 않는다. 실제 거부 건수가 먼저 발생해야 한다는 조건도 없다. | 집계 기능이나 보고 항목에서 확인한다. 26번과 구분하고 현재 횟수는 입력받지 않는다. | “records commands that failed checks or were refused” [DE-0003.02 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0003/02/)<br>“associated reason codes or event entries” [DE-0003.02 · 1문단 3문장](https://sparta.aerospace.org/technique/DE-0003/02/) |
| 28 · **명령 이력 보관** · 대상·관계 | **보관된 명령 이력의 누락·변조**<br>개별 명령 이력을 다루는 사례에는 이력이나 대응 기록이 필요하다. 집계 수치만으로는 이력이 확인되지 않는다. 버퍼·로그·파일 중 특정 방식일 필요는 없다. | 기존 기록과 명령 처리의 관계를 읽는다. 아무 저장소나 있다는 사실을 명령 이력 보관으로 치환하지 않는다. | “histories of accepted, rejected, and executed commands” [DE-0003.08 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0003/08/) |
| 30 · **실행 허용 목록 사용** · 대상·관계 | **탑재 실행 허용 목록의 변경**<br>허용 목록의 변경을 다루려면 목록이 존재해야 한다. 위성에 하나의 공통 정책이 있어도 각 프로세스가 자체 목록을 가질 필요는 없다. | 실행 정책의 범위에서 한 번 식별한다. 목록의 존재로 변경 권한을 추정하지 않는다. | “Whitelisting is used to prevent execution of unknown or potentially malicious software” [DE-0006 · 1문단 3문장](https://sparta.aerospace.org/technique/DE-0006/) |

### 탑재·지상 처리와 연결 관계

| 번호 · 속성 · 판정 | SPARTA에서 검토할 사례와 필요성 | 별도 입력 필요 여부 | Description 근거 |
| --- | --- | --- | --- |
| 34 · **궤도상 업데이트 절차** · 대상·관계 | **궤도상 갱신을 전달하는 절차의 침해**<br>지상에서 궤도상 위성에 갱신을 전달하는 절차가 대상이다. 원문은 지상에서의 준비·제작도 포함한다. 검토 시점에 특정 탑재체가 갱신 중이거나 탑재체별 갱신 플래그가 있어야 할 필요는 없다. | 갱신 절차와 그 절차가 지원하는 위성·대상의 관계를 확인한다. 궤도상 갱신이 실제로 시작되었다는 시점 값과 구분한다. | “produces and transmits updates to an on-orbit vehicle” [IA-0007.01 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0007/01/)<br>“build and packaging steps” [IA-0007.01 · 1문단 2문장](https://sparta.aerospace.org/technique/IA-0007/01/) |
| 37 · **구독자·애플리케이션 테이블 사용** · 사례 한정 | **메시지 구독 테이블 변경**<br>구독 테이블 수정 사례에는 테이블이 필요하다. 5문장은 기존 MIL-STD-1553 버스 구성에서 나타나는 유사 효과를 별도로 설명한다. 테이블이 없으면 첫 사례만 제외할 수 있다. 유사 효과만으로 두 사례의 전제까지 같다고 볼 수 없다. | 구독 테이블을 다루는 경우에만 그 존재를 확인한다. 일반 메시지 전달 기능이나 버스 구성에 이 값을 강제하지 않는다. | “via subscriber (or application) tables” [EX-0012.04 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0012/04/)<br>“Similar effects appear in legacy MIL-STD-1553 deployments” [EX-0012.04 · 1문단 5문장](https://sparta.aerospace.org/technique/EX-0012/04/) |
| 45 · **임무 모델의 학습·미세조정 데이터** · 대상·관계 | **학습 데이터 오염에 따른 임무 모델의 동작 변화**<br>대상은 해당 모델에 쓰인 학습·미세조정 데이터다. 지상에서 학습한 모델을 탑재체가 추론에만 써도 그 데이터의 출처는 여전히 관련된다. 검토할 위성 안에 학습 프로세스가 있을 필요는 없다. | 모델과 학습 데이터의 관계를 확인한다. 공급자 쪽 학습 과정이 모델 밖이면 미확인으로 두고 탑재체별 ‘학습 수행’을 강제하지 않는다. | “training corpus or fine-tuning set” [EX-0012.13 · 1문단 2문장](https://sparta.aerospace.org/technique/EX-0012/13/) |
| 49 · **호스트–호스티드 탑재체 데이터 연결** · 사례 한정 | **호스트–호스티드 탑재체 경계를 넘는 접근**<br>필요한 관계는 호스트와 호스티드 탑재체 사이의 경계다. 원문은 게이트웨이를 통한 교환과 호스트 컴퓨터에서의 탑재체 실행을 모두 든다. 후자는 공유 실행 환경으로 표현할 수 있다. 별도 DFD 데이터선은 공통 필수가 아니다. | 게이트웨이 사례에서는 기존 데이터 흐름을, 공유 실행 사례에서는 기존 호스팅 관계를 확인한다. 전력 연결만으로 어느 쪽도 확정하지 않는다. | “Hosted payloads exchange power, time, housekeeping, and data with the bus via defined gateways” [LM-0001 · 1문단 2문장](https://sparta.aerospace.org/technique/LM-0001/)<br>“payload processes execute on host compute” [LM-0001 · 1문단 4문장](https://sparta.aerospace.org/technique/LM-0001/) |
| 50 · **방문 비행체와 연결된 데이터 흐름** · 시점 상태 | **접속 중인 방문 비행체의 데이터 인터페이스를 통한 접근**<br>방문 비행체 인터페이스를 사용하는 순간에는 두 비행체 사이의 해당 접속이 성립해야 한다. 접안 기능의 보유만으로 실제 접속은 확인되지 않는다. 다만 시나리오 시작 전부터 이미 연결돼 있어야 하는 것은 아니다. | 접속 이벤트나 해당 시점에 활성인 연결에서 읽는다. 모델에 상태가 없을 때만 두 비행체와 시점을 선택해 접속을 표시한다. | “enable umbilicals that carry data and power” [LM-0004 · 1문단 2문장](https://sparta.aerospace.org/technique/LM-0004/)<br>“short-duration attach events” [LM-0004 · 1문단 1문장](https://sparta.aerospace.org/technique/LM-0004/) |
| 51 · **실행 환경의 파티션 격리 관계** · 대상·관계 | **서로 다른 실행 파티션 사이의 격리 침해**<br>원문은 분리 커널·하이퍼바이저가 관리하는 실행 격리 경계를 다룬다. 디스크 파티션 둘은 근거가 되지 않는다. 실행 경계가 하나의 호스트에 표현돼 있어도 되며 상대 파티션 도형 두 개를 요구할 근거는 없다. | 같은 호스트의 실행 영역·격리 관계에서 확인한다. 독립 요소로 이미 표현된 경우에만 상대 영역을 선택한다. | “mechanisms a separation kernel or hypervisor exposes for inter-partition communication” [LM-0005 · 1문단 1문장](https://sparta.aerospace.org/technique/LM-0005/) |
| 53 · **예비 지상 구간** · 대상·관계 | **예비 지상 관제 구간의 침해**<br>해당 임무에 예비 역할을 하는 지상 구간이 있어야 한다. 지상국 두 곳이 각각 다른 임무의 주 지상국이면 이를 충족하지 않는다. 예비 구간이 현재 운영 중이라는 조건은 대상 식별에 필요하지 않다. | 해당 임무의 지상 구간 역할을 확인한다. 역할이 모델에 있으면 요소 선택을 반복하지 않는다. | “the backup ground segment” [IA-0004.01 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0004/01/) |

## 기존에 제외한 31개

**제외**는 종전 질문을 인용한 사례의 필수 입력으로 만들 근거가 부족하다는 뜻이다. 사용자가 선택할 수 있어도 필요성 기준을 먼저 통과해야 한다. **한정**은 원래 뜻 그대로는 제외하되, 명시적으로 좁힌 사례에서는 기존 흐름·요소의 사실을 재사용할 가치가 있다는 뜻이다. 필요한 관계가 모델에 기록되지 않았다면 미확인으로 둔다. 특정 장치명·운영자명·파일 경로를 직접 입력하는 항목은 두지 않는다.

### 위성 상태·통신·명령

| 번호 · 종전 속성 · 권고 | 반례 또는 조건이 필요한 범위 | UI에서의 처리 | Description 근거 |
| --- | --- | --- | --- |
| 01 · **Safe Mode에서 실행 가능** · 제외 | Safe에서 한 프로세스가 중단되어도 다른 기능은 동작할 수 있다. 탑재체 활동 감소는 특정 프로세스의 지속 실행을 요구하지 않는다. | 프로세스별 기존 TMT 기능으로 열람 가능. 02번 위성 모드로부터 값을 채우지 않는다. | “reduces payload activity” [IA-0010 · 1문단 2문장](https://sparta.aerospace.org/technique/IA-0010/) |
| 03 · **Safe Mode 지원과 운용 권한** · 제외 | 위성이 현재 Safe인지와 그 모드를 해제할 권한이 누구에게 있는지는 서로 다른 질문이다. 권한 주체를 몰라도 인용된 정찰 대상은 설명할 수 있다. | 지원 여부와 권한을 묶은 공통 필드는 두지 않는다. | “safe-mode entry/exit criteria, command authority in safed states” [REC-0001.09 · 1문단 2문장](https://sparta.aerospace.org/technique/REC-0001/09/) |
| 04 · **Safe Mode용 명령 사전** · 제외 | Safe에서 같은 명령 사전을 계속 쓰는 설계도 가능하다. 원문의 ‘many designs’는 별도 사전이 있는 일부 구현에만 해당한다. | 02번 선택 시 사전 보유 여부를 추가로 요구하지 않는다. | “In many designs, safe-mode enables contingency command dictionaries” [EX-0011 · 1문단 2문장](https://sparta.aerospace.org/technique/EX-0011/) |
| 05 · **Safe Mode에서 쓰는 통신 경로** · 제외 | Safe에서도 주 수신 경로를 유지할 수 있다. 대체 경로를 명시한 설계에서만 그 경로가 의미를 갖는다. | Safe 선택 시 경로를 복제하지 않는다. 명시된 예비 RF 경로는 12번에 한 번만 지정. | “activate alternate receivers or antennas” [DE-0005 · 1문단 2문장](https://sparta.aerospace.org/technique/DE-0005/) |
| 08 · **운용 모드 보고 경로** · 제외 | 특정 모드 보고 흐름이 없어도 다른 징후로 Safe를 관측할 수 있다. 보고 경로 자체가 Safe라는 실제 상태를 결정하지도 않는다. | 관측 근거가 있는 경우 기존 텔레메트리 흐름을 참조. 모드의 필수 입력에서 제외. | “specific mode bits or beacon fields” [REC-0007 · 1문단 2문장](https://sparta.aerospace.org/technique/REC-0007/) |
| 09 · **운용 상태의 출처** · 제외 | 실제 모드가 유지된 채 보고값만 달라지는 경우가 있다. 출처는 어느 값을 보고 있는지 설명하지만 공격의 선행 상태는 아니다. | 증거 표시용으로만 구분. 보고값을 사용해 02번을 자동 변경하지 않는다. | “Falsifying only the reported state is instead Data Manipulation” [IMP-0008 · 1문단 5문장](https://sparta.aerospace.org/technique/IMP-0008/) |
| 10 · **전송 매체** · 한정 | 동일한 위성 간 데이터 교환을 광 링크로 바꾸어도 IA-0003의 연결은 유지된다. 반면 RF 신호를 특정한 EX-0016은 광 링크만 있는 모델의 그 흐름에 적용할 수 없다. | RF 전용 사례의 범위 확인에 기존 흐름의 매체를 재사용. 위성 전체에 ‘RF 사용’ 질문을 추가하지 않는다. | “Where spacecraft exchange data over inter-satellite links (RF or optical)” [IA-0003 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0003/)<br>“radio frequency energy” [EX-0016 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0016/) |
| 19 · **데이터 버스 프로토콜** · 제외 | 같은 프로토콜을 쓰는 물리적으로 다른 두 버스는 공통 버스가 아니다. 반대로 버스를 공유하는지는 프로토콜 제품명을 몰라도 모델에 표현할 수 있다. | 공유 여부가 관심사이면 동일 버스 참조를 확인한다. 37번의 특정 버스 예시는 해당 구현을 설명할 뿐, 모든 구독 테이블 사례에 프로토콜 선택을 요구하지 않는다. | “MIL-STD-1553, SpaceWire” [REC-0001.04 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0001/04/)<br>“share a common bus” [LM-0002 · 1문단 1문장](https://sparta.aerospace.org/technique/LM-0002/) |
| 22 · **송신 주체 인증** · 제외 | 인증 기능 구현, 인증 적용 대상, 특정 흐름의 현재 인증 상태는 서로 다르다. 인증 절차 자체를 다룬 EX-0003도 모든 송신 흐름이 인증 On이어야 한다고 하지는 않는다. | 인증 On/Off를 공통 필드로 추가하지 않는다. 인증 담당 역할이 명시되면 그 요소에서 확인. | “separate authentication from confidentiality” [DE-0003.07 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0003/07/)<br>“how the spacecraft validates authority” [EX-0003 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0003/) |
| 23 · **기밀성·무결성 적용** · 제외 | 기밀성만 제공하는 링크와 무결성만 제공하는 저장소를 하나의 On/Off로 표현하면 보호 대상도 기능도 구분되지 않는다. 원문은 둘 중 하나의 적용 방식을 다룬다. | 보호 대상과 기능이 구체화된 사례를 따로 검토할 수 있다. 두 기능을 묶은 공통 필드는 제외. | “how confidentiality or integrity is applied” [EX-0006 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0006/) |
| 24 · **중복 명령 수락 방지 유무·방식** · 제외 | 보호 유무는 [CM0033](https://sparta.aerospace.org/countermeasures/SPARTA)의 방어 설정이다. 보호가 없다는 사실만으로 특정 명령의 재실행이 성공하지 않고, 보호가 있어도 수락 창·시점·모드가 맞는 재전송이 가능할 수 있다. 카운터·시간 태그·수락 창도 설계마다 다르다. | 공격 그래프의 기본 UI와 `static.P`에 유무·방식을 요구하지 않는다. `EX-0001.01` 시도와 실제 수락·재실행 결과를 분리하고, 보호 수준은 별도 방어 평가에서 다룬다. | “When timing, counters, and mode preconditions align” [EX-0001.01 · 1문단 3문장](https://sparta.aerospace.org/technique/EX-0001/01/)<br>“counter or time-tag handling, anti-replay windows” [REC-0001.03 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0001/03/) |
| 25 · **중요 명령 인터록 사용** · 제외 | 인터록이 없어도 명령 체계의 다른 설계 정보를 조사할 수 있다. 인터록 자체를 다루는 별도 사례에만 그 존재를 확인할 이유가 있다. | 전체 명령 처리의 필수 체크에서 제외. | “critical-command interlocks and enable codes” [REC-0003.02 · 1문단 2문장](https://sparta.aerospace.org/technique/REC-0003/02/) |

### 기록·소프트웨어·서브시스템

| 번호 · 종전 속성 · 권고 | 반례 또는 조건이 필요한 범위 | UI에서의 처리 | Description 근거 |
| --- | --- | --- | --- |
| 29 · **로그 버퍼 방식** · 제외 | 저장할 수 있는 양이 제한된 로그는 순환 버퍼 외의 방식으로도 구현한다. 원문에 필요한 건 유한한 탑재 로그 공간이고 ‘순환’은 흔한 구현이다. | 순환/비순환 선택 제외. 명령 이력(28번)이 곧 유한한 감사 로그 버퍼라는 추론도 피한다. | “Spacecraft typically use ring buffers” [DE-0010 · 1문단 2문장](https://sparta.aerospace.org/technique/DE-0010/)<br>“finite on-board logging and telemetry buffers” [DE-0010 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0010/) |
| 31 · **명령 인자 검사** · 제외 | 인자 범위 표가 있어도 다른 모든 입력 검사가 구현됐다는 뜻은 아니다. 인자 검사가 없어도 C&DH에는 큐나 라우팅 표가 있을 수 있다. | 포괄적인 Checks Input 값을 필수로 묻지 않는다. | “argument limits and schemas” [EX-0012.10 · 1문단 2문장](https://sparta.aerospace.org/technique/EX-0012/10/) |
| 32 · **설정 데이터 보관** · 한정 | 설정표 없이도 소프트웨어 이미지를 갱신할 수 있다. 반면 IMP-0009의 설정 자체를 다루려면, 단순 복사본과 동작을 결정하는 기준 설정을 구별해야 한다. | 설정 사례에서 기존 저장소·처리 요소가 다루는 기준 설정의 역할을 확인. ‘설정 파일 보관 = 예’로 대체하지 않는다. | “source repositories and configuration tables” [IA-0007.01 · 1문단 2문장](https://sparta.aerospace.org/technique/IA-0007/01/)<br>“authoritative, non-executable settings” [IMP-0009 · 1문단 1문장](https://sparta.aerospace.org/technique/IMP-0009/) |
| 33 · **부팅·버전 보호 기능** · 제외 | Secure Boot와 버전 되돌리기 방지는 독립된 기능이다. 둘 중 하나가 없거나 둘 다 미확인이어도 펌웨어 설계 조사는 가능하다. | 두 기능을 결합한 공통 선택값을 요구하지 않는다. | “anti-rollback or secure-boot settings” [REC-0001.02 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0001/02/) |
| 35 · **운영체제 계열** · 제외 | Linux가 아닌 RTOS도 타이머·스케줄링 같은 OS 기능을 제공할 수 있다. Linux의 보급 추세는 필수 OS 지정의 근거가 아니다. | OS 계열은 이 설명의 필수 입력에서 제외. | “increasingly rely on Linux-based operating systems” [EX-0009.02 · 1문단 2문장](https://sparta.aerospace.org/technique/EX-0009/02/) |
| 36 · **스케줄링 방식** · 제외 | 고정 우선순위 대신 마감시간 기반 정책이어도 스케줄링이 존재한다. 특정 정책명을 알아야만 원문의 대상이 생기는 것이 아니다. | 방식 선택 제외. 스케줄러와 일정 자료를 같은 대상으로 간주하지 않는다. | “typically rely on real-time scheduling” [EX-0012.05 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0012/05/) |
| 38 · **시간 기준 공급원** · 한정 | 절대시각 사용 자체에는 GNSS가 필수가 아니다. GNSS 상실과 특정 기능의 시간 분배를 관련짓는 좁은 사례에서는 그 기능이 GNSS 시각에 실제 의존하는지가 달라진다. | GNSS 수신 자체와 시간 분배에 미치는 영향을 구분한다. 후자를 설명할 때만 수신 기능과 시간 공급자의 의존 관계를 확인한다. | “GNSS-derived time, crosslink-distributed network time, oscillator-disciplined UTC/TAI” [EX-0008.01 · 1문단 2문장](https://sparta.aerospace.org/technique/EX-0008/01/)<br>“GNSS bands” [EX-0016.03 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0016/03/)<br>“functions that depend on them, time distribution” [EX-0016.03 · 1문단 2문장](https://sparta.aerospace.org/technique/EX-0016/03/) |
| 39 · **사용 센서 종류** · 제외 | GNC 설계 조사에 별추적기나 특정 센서가 필수인 것은 아니다. 센서 측정값을 다루는 경우에도 다른 종류의 센서가 같은 역할을 할 수 있다. | 센서 종류 전체를 체크하는 필드는 제외. 사례가 특정 센서를 지칭하면 해당 센서 역할의 요소만 확인. | “star trackers, sun sensors, gyros/IMUs, GNSS” [REC-0001.06 · 1문단 2문장](https://sparta.aerospace.org/technique/REC-0001/06/)<br>“environmental and health sensors” [EX-0014.03 · 1문단 2문장](https://sparta.aerospace.org/technique/EX-0014/03/) |
| 40 · **추진 방식** · 제외 | 전기식과 화학식 모두 기동·추진 설계의 조사 대상이 된다. 추진계 자체를 다룬 EX-0012.07도 공통 전제로 추진 방식 한 가지를 고르지 않는다. | 필요할 때 추진 기능을 담당하는 기존 요소를 참조. 추진 방식 선택 제외. | “monoprop/biprop/electric” [REC-0001.06 · 1문단 2문장](https://sparta.aerospace.org/technique/REC-0001/06/)<br>“Propulsion relies on parameters and sensed values” [EX-0012.07 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0012/07/) |
| 41 · **능동 열제어 장치** · 제외 | 히터가 없어도 수동 열제어 설계를 조사할 수 있다. 히터, 온도조절기, 펌프의 목록은 임무마다 달라진다. | 장치 종류 체크 목록 제외. | “active control (survival and control heaters, thermostats, pumped loops)” [REC-0001.05 · 1문단 2문장](https://sparta.aerospace.org/technique/REC-0001/05/) |
| 42 · **부하 차단 우선순위 정책** · 제외 | 전력 제어에는 배터리 임계값 같은 다른 대상도 있다. EX-0012.09는 부하 차단 우선순위를 가능한 편집 항목 중 하나로 명시한다. 그 정책 자체를 다루는 경우에만 존재가 중요하다. | 전력 요소의 필수 질문에서 제외. 실제 우선순위나 정책 이름 입력 불필요. | “load-shed priorities” [REC-0001.08 · 1문단 2문장](https://sparta.aerospace.org/technique/REC-0001/08/)<br>“load-shed priorities” [EX-0012.09 · 1문단 2문장](https://sparta.aerospace.org/technique/EX-0012/09/) |
| 43 · **탑재체 운용 모드** · 제외 | 탑재체가 별도 운용 모드를 갖지 않아도 탑재체 설계 조사는 가능하다. 위성의 Safe와 탑재체 운용 모드도 동일한 값이 아니다. | 임무별 모드명 자유 입력 제외. 02번의 위성 모드를 탑재체 모드 필드로 복제하지 않는다. | “payload type, operating modes, command set” [REC-0001.07 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0001/07/) |
| 44 · **생성·보관하는 데이터 종류** · 한정 | 원시 프레임과 전처리 산출물 모두 원문에 포함된다. 세부 처리 레벨은 필수가 아니지만 파일이 탑재체 데이터 또는 관련 메타데이터인지에 따라 대상 범위가 달라진다. | 해당 사례에만 기존 데이터 흐름·저장소의 역할을 확인. 제품 종류나 처리 레벨은 고정 선택지로 추가하지 않는다. | “Payload data, and the metadata that gives it meaning” [EX-0012.06 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0012/06/) |

### 복구·지상 구간·외부 관계

| 번호 · 종전 속성 · 권고 | 반례 또는 조건이 필요한 범위 | UI에서의 처리 | Description 근거 |
| --- | --- | --- | --- |
| 46 · **복구 이미지 위치** · 제외 | 별도 복구 파티션이 없어도 다른 비휘발성 이미지나 초기화 경로가 있을 수 있다. 복구 이미지의 특정 위치는 공통으로 필요하지 않다. | 복구 파티션을 명시적으로 모델링한 경우에만 기존 저장소 참조. 위치 이름이나 경로 입력 제외. | ““golden” fallback partitions” [PER-0001 · 1문단 2문장](https://sparta.aerospace.org/technique/PER-0001/) |
| 47 · **배포 산출물 서명** · 제외 | 서명 절차가 없는 개발 조직도 비행 소프트웨어를 개발한다. 서명 업무를 조사할 수 있다는 설명은 산출물의 실제 서명 여부를 요구하지 않는다. | 산출물 서명 On/Off를 이 정찰 기법의 필수 입력에서 제외. | “code-signing workflows” [REC-0006 · 1문단 2문장](https://sparta.aerospace.org/technique/REC-0006/) |
| 48 · **지상국 서비스 운영 주체** · 한정 | 행위자가 상업 지상국을 이용한다는 설명만으로 임무 지상국이 외주라는 결론은 나오지 않는다. RD-0002.02처럼 제3자 지상 시스템 자체를 다루면 **그 대상**이 제3자가 제공·운영하는 시스템인지 구별할 필요가 있다. | 해당 지상 시스템과 외부 운영 주체의 기존 관계만 확인. 임무 전체에 공급자 하나를 지정하거나 담당자 이름을 받지 않는다. | “commercial ground networks” [RD-0001.02 · 1문단 1문장](https://sparta.aerospace.org/technique/RD-0001/02/)<br>“Third-party networks (commercial ground stations, hosted modems, cloud-integrated ground-station services)” [RD-0002.02 · 1문단 1문장](https://sparta.aerospace.org/technique/RD-0002/02/) |
| 52 · **임무 자료 보관소** · 제외 | 처리 파이프라인에서 같은 종류의 데이터를 다룰 수 있어 특정 아카이브 DB가 없어도 원문의 다른 사례가 남는다. | 자료 보관소를 모든 지상 모델의 필수 참조로 두지 않는다. | “telemetry processing pipelines, or archive databases” [EXF-0007 · 1문단 2문장](https://sparta.aerospace.org/technique/EXF-0007/) |
| 54 · **지상국 교신 일정** · 제외 | 교신 일정은 수집할 수 있는 정보다. 일정표에 패스가 있다는 사실만으로 그 시점에 실제 교신 중이거나 어떤 행위가 가능하다고 판정할 수 없다. | 일정은 시나리오 맥락으로만 표시 가능. 이 설명을 위해 시간대나 일정 ID를 요구하지 않는다. | “ground pass schedules, DSN or commercial network windows” [REC-0002.03 · 1문단 2문장](https://sparta.aerospace.org/technique/REC-0002/03/) |
| 55 · **외부 유지보수 담당** · 제외 | 공급자가 업데이트를 제공하고 원격 유지보수는 임무 내부에서 할 수도 있다. 공급자 관계를 설명하는 데 외부 유지보수 담당자 한 명은 필수가 아니다. | 이미 표현된 조직·지원 관계를 참조할 수 있다. 담당자 ID나 이름 입력 제외. | “remote administration of ground software and modems” [IA-0009.02 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0009/02/) |

<a id="crosscheck"></a>

## 기존 표로 구별되지 않는 설계

**결론은 두 가지다.** 기존 24개는 각각 표에 명시한 사례에서 전제조건의 일부로 참조할 수 있다. 다만 24개를 모두 입력해도 같은 답을 가진 두 설계가 서로 다른 SPARTA 사례 범위에 놓일 수 있다. 56~60번은 특정 사례에서 전제조건의 일부가 될 수 있다. 61번은 특정 로그의 시각까지 영향을 받는다는 주장을 할 때만 필요하다. 선택 가능한 설계 정보와 현재 공격 성립 여부는 별개로 판단한다.

**검토 범위와 방법.** 24개 행에 인용된 대표 technique ID를 상위 ID별로 묶으니 16개 계열이었다. 이 계열의 상위·하위 항목 50개를 빠짐없이 대조했다. 24개 대표 ID 외에 부모·형제 항목 26개가 포함된다. 기존 55행의 인용 근거까지 합하면 같은 URL을 한 번만 센 상세 페이지가 81개다. 아래 각 행은 기존 DFD의 도형과 55개 후보에 대한 답을 같게 유지한 채, 원문에 적힌 사실 하나만 달라지는 두 설계의 예다. 이로써 누락을 확인할 수 있다. 이 범위 밖의 모든 기법까지 포괄한다는 결론은 내릴 수 없다. [SPARTA 기법 목록](https://sparta.aerospace.org/technique/SPARTA)

| 후보 · 필요한 사실 | 기존 값이 같아도 달라지는 두 설계 | 사용자가 확인할 위치와 선택 | 원문 근거 |
| --- | --- | --- | --- |
| 56 · **명령 수신기의 신호 레벨 관련 설정을 변경할 수 있는가** | 양쪽 다 14번의 동기 상태를 보고한다. A는 수신 레벨 관련 설정값을 갖고 있고 변경할 수 있다. B의 해당 값은 고정돼 있다. 보고 기능이나 현재 신호 세기만으로 A와 B를 가를 수 없다. | 통신 모듈의 명령 수신 기능 · 설계상 변경 가능 / 고정 / 해당 설정 없음 / 미확인. AGC는 원문이 든 예다. 수신 신호의 실측값이나 변경 권한까지 묻지 않는다. | “received signal parameters” [DE-0003.04 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0003/04/)<br>“values related to the antenna signaling that are modifiable” [DE-0003.04 · 1문단 3문장](https://sparta.aerospace.org/technique/DE-0003/04/) |
| 57 · **브리지·게이트웨이에 내부 경로 매핑이 있는가** | 양쪽 모두 37번의 구독자 테이블이 없고 같은 두 인터페이스를 연결한다. A는 주소·포트 매핑으로 경로를 정하고 B는 고정 배선으로 연결한다. DFD의 선 두 개가 어느 구현인지 말해 주지 않는다. | 해당 처리 요소에서 내부 경로 매핑 역할을 확인한다. 모델에 역할이 없으면 있음 / 없음 / 미확인. 매핑표 내용을 입력하지 않는다. | “address/port maps define how traffic traverses bridges and gateways” [EX-0012.02 · 1문단 2문장](https://sparta.aerospace.org/technique/EX-0012/02/) |
| 58 · **궤도상에서 암호 설정을 선택·전환할 수 있는가** | 양쪽 모두 통신에 인증·암호화를 적용한다. A는 궤도상에서 암호 프로파일을 전환할 수 있고 B의 프로파일은 고정이다. 22·23번의 현재 보호 여부는 같다. | 해당 암호 기능의 설계값 · 궤도상 선택 가능 / 고정 / 미확인. 원문의 선택·전환 사례에서만 사용한다. | “allow on-orbit selection of algorithms, keys, profiles” [DE-0003.07 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0003/07/) |
| 59 · **위성 자체의 위치 추정에 GPS 궤도력을 사용하는가** | 양쪽 모두 시간 기준에 GPS를 쓴다. A는 GPS 궤도력을 자체 위치 계산에도 쓰고 B는 시각만 얻고 위치는 별도 자료로 계산한다. 38번의 시간원이나 39번의 센서 종류가 같아도 결과가 갈린다. | 위성 항법 처리에서 ‘자체 위치 추정에 GPS 궤도력 사용’의 예 / 아니오 / 미확인. 데이터와 소비 기능이 이미 연결돼 있으면 그 관계를 읽는다. 원본 PNT 탑재체의 사용자 대상 신호 방송 역할만으로 ‘예’를 고르지 않는다. | “use ephemeris data from GPS satellites to estimate its own position in space” [DE-0003.10 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0003/10/) |
| 60 · **보안 감시 기능이 어떤 AI/ML 모델에 의존하는가** | A와 B 모두 학습 데이터가 있는 같은 종류의 모델을 사용한다(45번). A에서는 보안 감시가 그 모델에 의존한다. B에서는 과학 영상 분류에만 쓴다. B도 일반 학습 데이터 사례에는 해당할 수 있다. | 45번과 연결해 보안 감시 처리에서 기존 모델 담당 요소 선택 / 없음 / 미확인. 모델을 독립 요소로 표현하지 않은 설계는 해당 처리 역할에서 보안 감시 의존 여부만 선택할 수 있다. | “When security monitoring relies on AI/ML” [DE-0003.12 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0003/12/)<br>“the training data itself is a target” [DE-0003.12 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0003/12/) |
| 61 · **운용 기록이 어느 기준 시각을 따르는가** | 양쪽 모두 같은 외부 시간원과 독립 시계를 쓴다. A의 이벤트 로그는 위성 기준 시각을 따르고 B의 로그는 독립 시각을 따른다. 38번의 시간원 종류만으로 해당 로그에 미치는 영향을 판단할 수 없다. | 해당 기록의 시각 필드가 위성 기준 시각을 따르는지 예 / 아니오 / 미확인. 시계와 기록의 관계가 이미 있으면 이를 읽는다. 특정 기록의 시각에 미치는 영향을 설명할 때 사용한다. 시계 자체를 다루는 모든 사례에 로그 관계를 요구하지 않는다. | “the spacecraft’s authoritative time” [DE-0003.09 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0003/09/)<br>“telemetry, event logs, and command histories” [DE-0003.09 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0003/09/)<br>“maintain multiple time bases and distribute time” [EX-0012.12 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0012/12/) |

**기존 정보로 답할 수 있는 경우.** 위성→지상 트래픽(“spacecraft-to-ground traffic” [EXF-0003.02 · 1문단 1문장](https://sparta.aerospace.org/technique/EXF-0003/02/))는 DFD에 명시된 위성→지상 방향으로 확인할 수 있다. 이것으로 확인되는 사실은 방향뿐이다. WDT와 SDR(“watchdog parameters” [DE-0003.11 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0003/11/) · “Programmable SDRs” [EXF-0006.01 · 1문단 1문장](https://sparta.aerospace.org/technique/EXF-0006/01/))도 각각 기존 07번의 WDT와 15번의 SDR 역할을 참조할 수 있다. 기법 수에 맞춰 필드를 복제할 필요가 없다.

**정보가 부족하면 미확인으로 두는 경우.** 지상국을 그려 놓았어도 어느 임무가 소유하는지는 확인되지 않을 수 있다. 저장소가 있어도 레지스터나 특정 메모리 관리 서비스를 표현한 것은 아니다. 이런 경우를 일반적인 ‘지상국 있음’, ‘저장소 있음’으로 통과시키지 않는다. 설계 자료로 실제 역할을 구별할 수 있을 때만 선택을 받는다. “mission-owned ground system” [IA-0007.02 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0007/02/) · “internal registers” [EX-0012.01 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0012/01/) · “load services” [EX-0012.03 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0012/03/)

56·58번에서 ‘고정’은 설계 문서에 명시된 조정·선택 기능이 없다는 뜻이다. 정상 운용 인터페이스에 선택 기능이 없다는 사실만으로 모든 변경 가능성이나 technique 전체를 배제할 수 없다. 60번의 ‘없음’도 해당 보안 감시 기능과 모델 사이의 관계에만 적용한다.

**기존 24개에 적용한 표현 수정.** 07·26·27번은 화면에서 ‘사용’이라고만 쓰면 ‘현재 켜져 있음’ 또는 ‘현재 건수가 있음’으로 읽힐 수 있다. 세 행을 설계상 타이머·집계 기능의 **존재**로 명확히 했다. 17번에서 확인할 범위는 모드 전환 또는 관련 설정 변경에 한정된다. 정상 운영자에게 그 변경 권한이 있는지는 별도 사실이다. 각 행의 원문 인용과 적용 범위는 기존 번호에서 확인할 수 있다.

## 고정 전 확인할 예

| 같은 위성 모델에서 바꿔 보는 값 | 기대하는 검토 결과 |
| --- | --- |
| 시점 1에서 A만 Operational에서 Safe로 변경 | A의 요소들이 참조하는 위성 모드만 바뀐다. B의 모드, A의 다른 시점, A의 FDIR·WDT 등 설계값은 독립적이다. |
| 다운링크에 모드는 하나이고 전송률은 변경 가능 | 모드 전환 사례는 제외되고 설정 변경 사례는 남는다. 이를 구별하는 화면에서만 ‘관련 설정 변경만’을 쓴다. |
| 추론 전용 탑재체와 지상 학습 처리를 함께 배치 | 학습 데이터는 지상 모델과의 관계로 확인할 수 있다. 탑재체에 별도의 ‘학습 수행’ 필드를 만들 필요가 없다. |
| 예비 흐름 하나를 선택한 후 이름을 변경 | 12번의 참조 ID와 수신 모듈은 그대로다. 같은 이름을 가진 다른 위성의 흐름으로 바뀌지 않는다. |
| 기존 흐름의 매체가 광 / RF / 미확인인 세 경우를 비교 | RF 한정 사례에서 각각 ‘해당 범위 밖 / 매체 사실 확인 / 미확인’이다. 위성 간 통신 일반에서는 광과 RF 모두 가능하다. |
