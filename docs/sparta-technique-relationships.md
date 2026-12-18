# SPARTA 기법 사이의 선후 관계와 문장별 근거

**비-IMP 기법끼리도 선후 관계를 뒷받침하는 서술이 있다.** REC-0005는 통신 관측 자료로 트래픽 분석과 시간차 분석을 할 수 있다고 한 문장에서 두 활동을 구분한다. 각각 EXF-0002.03과 EXF-0002.04의 Description에서 그 의미를 확인할 수 있다.

2026-12-02 검토 범위는 공식 목록의 제목에 `[DEPRECATED]`가 없는 **현행 220개 ID**다. 보관한 목록 226개에서 폐기 표시 6개를 제외하면 비-IMP 212개와 Impact 8개가 남는다. 12월 2일 재검토 후 1절에 수록한 비-IMP 쌍은 **직접 언급 3쌍, 조건부 6쌍, 공통 선후 미채택·보류 9쌍**이다. 이 수치는 양쪽 원문과 판단 이유를 적은 사례의 수다. 미수록 기법은 선행·후속 관계 미판정으로 둔다. [SPARTA Techniques 목록](https://sparta.aerospace.org/technique/SPARTA)

[재검토 범위와 미판정 처리](#relation-audit) · [비-IMP 연결 근거](#non-impact-pairs) · [비-IMP 연결을 보류한 근거](#non-impact-hold) · [플러딩·스푸핑 전제 재검토](#flood-spoof-review) · [현행 Impact 8개 대조](#impact-audit) · [현행 220개 ID별 검토 기록](#coverage)

<a id="relation-audit"></a>

## 12월 2일 재검토 · 미수록 기법을 어떻게 처리하는가

이전 표에서 비-IMP 사이에 방향을 제시한 7쌍에 등장한 서로 다른 ID는 10개였다. 이번에 **비-IMP 212개 ID의 식별 인용 212개**와 **종전 14개 비교 행의 직접 링크가 붙은 인용 29개**를 12월 1일에 확보한 각 Description과 대조해 모두 해당 본문에 있음을 확인했다. 같은 본문 집합에서 다른 기법 ID를 문자 그대로 언급한 경우는 IA-0013의 IA-0006 인용 한 건이었다. 이 확인은 출처와 인용 범위에 관한 것이다. **212개를 서로 짝지은 모든 방향의 의미 검증은 끝나지 않았다.** 이번에는 아래 조건부 두 관계와 VCC 사례의 분류를 추가 검토했다.

| 상황 | SATVAL에서 남길 판정 |
| --- | --- |
| 해당 ID의 선행·후속 쌍이 아직 없다 | **선행 미판정 / 후속 미판정**을 독립적으로 기록한다. 누락된 간선으로 시작·종료를 정하지 않는다. |
| T 이전에 상태·자료·권한이 필요하지만 이를 제공한 기법이 특정되지 않는다 | T의 전제로 해당 사실과 근거를 남긴다. 시나리오의 초기 입력으로 이미 주어졌는지, 앞선 사건에서 도출됐는지 그 모델에서 확인한다. |
| T 다음에 관측 결과가 있지만 다음 기법은 특정되지 않는다 | 관측 결과를 T의 후속 사실로 둔다. 그 사실이 선택한 목표를 충족하면 시나리오는 거기서 끝날 수 있다. |
| 특정 시나리오를 한 기법으로 설명할 수 있다 | 선택한 Entry의 초기 사실이 T의 전제를 뒷받침하고, T의 결과가 지정한 목표를 충족하는지 확인한다. 같은 기법도 다른 위성·다른 목표에서는 중간 단계가 될 수 있다. |

## 선후 관계 표를 읽는 법

- **→ 원문에 후속 활동이나 결과가 있다.** A의 Description에 순서 또는 인과 표현이 있고, B의 Description에서 그 활동·결과에 해당하는 정의를 확인했다. 문장이 가능성을 나타내면 화살표도 가능성을 뜻한다.
- **⇢ 두 설명을 대조한 해석이다.** A의 결과와 B가 사용하는 사실이 맞지만, 두 문장은 같은 사건이 실제로 이어졌다고 명시하지 않는다. 표에 적은 가정을 별도로 확인해야 한다.
- **Impact로 향하는 화살표**는 사건 뒤에 나타날 수 있는 결과의 분류다. 두 번째 공격을 실행하거나 공격이 성공했다고 세지 않는다. 자원 경합이나 보호 모드 전환처럼 정상 장애에서도 가능한 결과는, 그 효과가 의도적으로 유발됐다는 근거 없이 공격으로 확정할 수 없다.
- 검토 단위는 상세 페이지의 **Description**이다. 이 본문에서 다른 기법 ID를 문자 그대로 적은 사례는 IA-0013에서 IA-0006을 인용한 한 곳이었다. 이름·행위·결과를 문장으로 설명하는 경우까지 읽었고, 아래의 ID 쌍은 그 문장을 대조한 판정이다. 전수 확인한 페이지 수와 선정한 관계 수는 구별한다.

<a id="non-impact-pairs"></a>

## 1. 비-IMP 기법 사이의 관계

### A가 후속 활동을 직접 언급한 3쌍

여기서 ‘직접’이라는 말은 A의 Description에 후속 활동의 이름과 쓰임이 나온다는 뜻이다. **그 자료로 B를 할 수 있다**는 근거이며, **실제로 B를 했다**는 기록과는 구별한다. 부모 REC-0005와 하위 REC-0005.01이 같은 통신 관측을 가리킬 수 있다.

| 기법과 방향 | 문장이 지지하는 연결과 한계 | 양쪽 Description 근거 |
| --- | --- | --- |
| **REC-0005 → EXF-0002.03**<br>통신 관측 → 트래픽 분석 | **원문이 후속 활동을 명시한다.** REC-0005는 앞서 얻은 메타데이터가 트래픽 분석에 쓰일 수 있다고 말한다. EXF-0002.03은 그 활동을 별도 기법으로 설명한다. 수집 후 실제로 흐름을 분석한 경우에 두 활동을 순서대로 표시할 수 있다. 수집 기록만 있으면 분석은 가능성으로 남는다. | <a id="src-rec-0005"></a>“can support traffic analysis” [REC-0005 · 1문단 5문장](https://sparta.aerospace.org/technique/REC-0005/)<br><a id="src-exf-0002-03"></a>“analyze traffic flow” [EXF-0002.03 · 1문단 1문장](https://sparta.aerospace.org/technique/EXF-0002/03/) · <a id="src-exf-0002-03-space"></a>“In the space environment, specifically with relays and constellations” [EXF-0002.03 · 1문단 3문장](https://sparta.aerospace.org/technique/EXF-0002/03/) |
| **REC-0005 → EXF-0002.04**<br>통신 관측 → 시간차 분석 | **A가 후속 활동을 이름으로 명시한다.** REC-0005는 메타데이터가 시간차 분석을 지원할 수 있다고 하고, B는 응답 지연처럼 측정된 시간차를 분석한다고 설명한다. 송신 주기를 안다고 해서 응답 시간차까지 측정한 것은 아니다. 실제로 어떤 시간 자료를 분석했는지에 따라 EXF-0002.03과 구별한다. | “can support traffic analysis, timing attacks” [REC-0005 · 1문단 5문장](https://sparta.aerospace.org/technique/REC-0005/)<br>“precise measurement turns that variance into information” [EXF-0002.04 · 1문단 1문장](https://sparta.aerospace.org/technique/EXF-0002/04/) · “response latencies” [EXF-0002.04 · 1문단 2문장](https://sparta.aerospace.org/technique/EXF-0002/04/) |
| **REC-0005.01 → EXF-0002.03**<br>업링크 관측 → 트래픽 분석 | **하위 기법도 후속 활동을 직접 명시한다.** REC-0005.01은 관측한 업링크의 트래픽 분석에서 명령 주기를 파악할 수 있다고 한다. 바로 위 부모 기법 사례의 세부 형태다. 같은 업링크 관측 한 건에 부모와 자식을 각각 독립 사건으로 더하지 않는다. | “traffic analysis can reveal command cadence” [REC-0005.01 · 1문단 5문장](https://sparta.aerospace.org/technique/REC-0005/01/)<br>[EXF-0002.03 · 트래픽 분석의 정의](#src-exf-0002-03) |

### 두 Description을 대조한 조건부 연결 6쌍

A에서 B로 넘겨진 자료 또는 두 사건이 가리키는 실제 상태를 확인해야 한다. 아래 관계는 두 ID 사이의 순서가 SPARTA에 공식 간선으로 등록됐다는 뜻이 아니다.

| 기법과 방향 | 두 문장이 이어지기 위해 확인할 사실 | 양쪽 Description 근거 |
| --- | --- | --- |
| **REC-0005.02 ⇢ REC-0007**<br>다운링크 자료 수집 ⇢ Safe Mode 징후 판독 | **두 설명을 대조한 해석.** 첫 설명에서 다운링크 자료가 모드 전환을 드러낼 수 있고, 둘째 설명에서는 모드 비트·비콘이 판독 대상이다. 같은 위성의 해당 자료에서 Safe 징후를 실제로 판독한 경우에만 앞뒤가 연결된다. Safe Mode 진입과 그 징후를 관찰했다는 사실은 별도다. | <a id="src-rec-0005-02"></a>“can disclose mode transitions, battery and thermal margins, safing events” [REC-0005.02 · 1문단 2문장](https://sparta.aerospace.org/technique/REC-0005/02/)<br><a id="src-rec-0007-obs"></a>“specific mode bits or beacon fields” [REC-0007 · 1문단 2문장](https://sparta.aerospace.org/technique/REC-0007/) |
| **REC-0005 ⇢ REC-0002.03**<br>통신 관측 ⇢ 운용 주기 파악 | **두 설명을 대조한 해석.** 통신 관측에서 도출할 수 있는 운용 주기가 뒤 기법의 수집 항목과 겹친다. 그 주기를 해당 관측 자료에서 얻었다는 근거가 있어야 한다. 공개 일정표에서 이미 알고 있던 주기라면 이 순서를 표시할 수 없다. | <a id="src-rec-0005-rhythm"></a>“derive operational rhythms” [REC-0005 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0005/)<br><a id="src-rec-0002-03"></a>“daily/weekly activity rhythms” [REC-0002.03 · 1문단 2문장](https://sparta.aerospace.org/technique/REC-0002/03/) |
| **REC-0002.01 ⇢ REC-0008.04**<br>임무 식별자 대조 ⇢ 공급기관 관계 확인 | A는 동일 비행체의 식별자를 대조하면 공급기관을 발견하는 데 도움이 된다고 한다. B의 대상은 기관 사이의 계약·운영 관계다. 식별자로 찾은 기관이 **같은 임무의 관계 조사에서 실제로 사용된 경우**만 이어진다. 업체 이름 하나를 알아냈다고 관계까지 확인한 것은 아니다. | “These identifiers allow cross-reference” [REC-0002.01 · 1문단 3문장](https://sparta.aerospace.org/technique/REC-0002/01/) · “vendor ecosystem discovery” [REC-0002.01 · 1문단 3문장](https://sparta.aerospace.org/technique/REC-0002/01/)<br>“map contractual and operational relationships” [REC-0008.04 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0008/04/) |
| **EX-0012.09 ⇢ REC-0007**<br>전력계 변화로 인한 Safe 진입 ⇢ 그 징후 관측 | A는 전력계 변화의 가능한 결과로 반복적인 safing을 든다. B는 이미 Safe에 들어간 비행체의 징후를 관찰한다. **같은 위성의 실제 전환과 그 전환의 징후를 관측한 별도 행위**가 확인돼야 한다. 전압 저하만 있었거나 단지 보고값만 바뀌었다면 이 연결은 성립하지 않는다. | “producing brownouts, repeated safing, or premature capacity loss” [EX-0012.09 · 1문단 3문장](https://sparta.aerospace.org/technique/EX-0012/09/)<br>“has entered a safed or survival configuration” [REC-0007 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0007/) |
| **REC-0002.01 ⇢ REC-0002.02**<br>식별자 대조 ⇢ 운용기관 확인 | **M · 조건부.** 식별자로 대조한 특정 운용자 자료에서 바로 그 임무의 운용기관을 확인한 경우다. 두 기법이 같은 상위 분류에 속한다는 사실만으로 순서를 정할 수 없다. 기관을 별도로 알고 있었다면 연결 근거가 없다. | “regulatory filings, and operator materials” [REC-0002.01 · 1문단 3문장](https://sparta.aerospace.org/technique/REC-0002/01/)<br>“the owner/operator” [REC-0002.02 · 1문단 2문장](https://sparta.aerospace.org/technique/REC-0002/02/) |
| **EX-0013 ⇢ REC-0007**<br>보호 모드 전환 ⇢ 같은 위성의 Safe 징후 관측 | **M · 조건부.** 2절에 나뉘어 있던 상태와 관측을 비-IMP 쌍에서도 찾을 수 있게 했다. 해당 보호 모드가 임무에서 Safe 또는 Survival에 해당하고 실제로 전환됐으며 그 뒤 해당 위성의 징후가 관측된 경우에만 잇는다. 보호 모드라는 단어 하나로 REC-0007을 확정하지 않는다. | “autonomy entering protective modes” [EX-0013 · 1문단 3문장](https://sparta.aerospace.org/technique/EX-0013/)<br>“entered a safed or survival configuration” [REC-0007 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0007/) |

<a id="non-impact-hold"></a>

### 공통 선후 관계를 채택하지 않았거나 방향을 보류한 9쌍

| 비교한 비-IMP 기법 | 화살표를 그릴 수 없는 이유 | 양쪽 Description 근거 |
| --- | --- | --- |
| **IA-0013 / IA-0006** | **반대 방향.** IA-0013이 IA-0006의 ID를 직접 인용하면서 두 관계가 역방향이라고 명시한다. 하나가 끝나면 다른 하나가 시작된다는 뜻으로 그리면 원문 의미가 바뀐다. | <a id="src-ia-0013"></a>“The inverse of "IA-0006: Compromise Hosted Payload"” [IA-0013 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0013/)<br><a id="src-ia-0006"></a>“into the host spacecraft” [IA-0006 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0006/) |
| **EX-0012.13 / DE-0003.12** | **같은 사건의 중복 분류 가능.** 전자는 학습 데이터와 모델 동작, 후자는 보안 감시 모델의 학습 데이터와 감시 결과에 주목한다. 같은 데이터 변경 한 건에 두 설명이 맞을 수 있다. 두 번째 변경이 뒤따른다는 근거는 없다. | <a id="src-ex-0012-13"></a>“training corpus or fine-tuning set” [EX-0012.13 · 1문단 2문장](https://sparta.aerospace.org/technique/EX-0012/13/)<br><a id="src-de-0003-12"></a>“When security monitoring relies on AI/ML” [DE-0003.12 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0003/12/) |
| **EX-0012.06 / DE-0002.01** | **결과는 비슷하고 원인은 다를 수 있다.** A는 탑재체 데이터 때문에 지상 처리기가 자료를 폐기하거나 오분류하는 경우를 든다. B는 지상 시스템 자체의 처리·표시가 방해받는 경우다. 정상적인 지상 처리기가 손상된 자료를 폐기했다는 관측으로 B를 추가할 수 없다. | “ground pipelines silently discard or misclassify products” [EX-0012.06 · 1문단 4문장](https://sparta.aerospace.org/technique/EX-0012/06/)<br>“access to the ground system” [DE-0002.01 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0002/01/) |
| **EX-0010.03 / DE-0007** | **같은 사건을 서로 다른 관점에서 설명할 수 있다.** 두 설명 모두 루트킷이 상태 보고에 관여해 실제 동작을 숨기는 경우를 든다. 루트킷의 존재와 보고 가시성 저하를 구분할 수 있지만, ID가 둘이라는 이유로 은폐 행위 두 건을 만들 수는 없다. | “mechanisms that report system state” [EX-0010.03 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0010/03/)<br>“interposing on reporting paths” [DE-0007 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0007/) |
| **PER-0005 / LM-0007** | **같은 자격을 사용해도 확인할 사실이 다르다.** A는 접근 권한이 유지되는지, B는 서로 다른 신뢰 경계를 넘었는지를 다룬다. 실제로 접근이 지속됐다는 기록만으로 경계 간 이동이나 사건 순서가 정해지지 않는다. | “maintain persistent access” [PER-0005 · 1문단 1문장](https://sparta.aerospace.org/technique/PER-0005/)<br>“to cross boundaries” [LM-0007 · 1문단 1문장](https://sparta.aerospace.org/technique/LM-0007/) |
| **RD-0001.02 / RD-0002.02** | **같은 지상 사업자가 등장해도 독립된 사건일 수 있다.** A의 서비스 이용과 B의 제3자 환경 침해를 대조했다. 서비스 임차 기록은 그 사업자의 인프라나 계정이 침해됐다는 증거가 아니다. | “rent time on commercial ground networks” [RD-0001.02 · 1문단 1문장](https://sparta.aerospace.org/technique/RD-0001/02/)<br>“compromise provider portals/APIs” [RD-0002.02 · 1문단 2문장](https://sparta.aerospace.org/technique/RD-0002/02/) |
| **DE-0002.03 / REC-0007** | **희소한 다운링크는 Safe 진입과 원인이 같다고 볼 수 없다.** A에서는 위성이 계속 동작하면서 최소 비콘만 내보낼 수 있다. B에서는 이미 Safe에 들어간 위성의 징후를 본다. ‘비콘만 수신’이라는 관측 하나로 어느 쪽이 선행했는지 정하지 않는다. | “emit only minimal beacons” [DE-0002.03 · 1문단 2문장](https://sparta.aerospace.org/technique/DE-0002/03/)<br>[REC-0007 · Safe 징후의 정의](#src-rec-0007-obs) |
| **EX-0016 / EX-0013** | **재밍을 플러딩의 필수 선행으로 채택하지 않음.** 재밍은 신호 이용 불능, 플러딩은 통신·처리 경로의 처리 부담을 다룬다. RF에서 한 사건이 두 설명과 겹칠 수 있지만 정상 형식 명령을 처리하는 플러딩 사례도 있다. | “deny the use of a signal” [EX-0016 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0016/)<br>“legitimate telecommands or bus messages” [EX-0013.01 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0013/01/) |
| **REC-0005 / EX-0014** | **도청을 스푸핑의 필수 선행으로 채택하지 않음.** 통신을 수집한 사건과 위조 입력이 정상 입력으로 처리된 사건은 별도로 확인한다. 센서 측정값 사례가 도청 없는 반례다. | “capture mission communications” [REC-0005 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0005/)<br>“fabricated or biased measurements” [EX-0014.03 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0014/03/) |

<a id="flood-spoof-review"></a>

## EX-0013·EX-0014의 전제와 결과를 문장별로 다시 읽은 결과

**검토 단위.** EX-0013과 하위 2개, EX-0014와 하위 5개의 Description을 각각 대조했다. 선행 후보인 EX-0016 Jamming과 REC-0005 Eavesdropping의 정의도 반대 방향에서 읽었다. **H**는 해당 구분이나 가능한 결과를 원문에서 확인한 등급이다. 한 위성에서 그 결과가 실제 발생했는지는 시나리오의 별도 판단이다.

### EX-0013 Flooding · 재밍 가설과 원문의 결과

| 원문 위치 | 구분 | SATVAL에서 보존할 의미 |
| --- | --- | --- |
| [1문단 1~2문장](https://sparta.aerospace.org/technique/EX-0013/) | 행위 정의와 적용 대상 · H | 통신 또는 처리 경로가 감당하기 어려운 부하를 받는 경우다. 원문은 무선 링크 외에도 애플리케이션 처리와 내부 버스를 든다. 과부하는 기법의 작동을 설명하는 말이고, 앞서 별도의 재밍 사건이 있었다는 전제는 아니다. |
| [1문단 3문장](https://sparta.aerospace.org/technique/EX-0013/) | 가능한 결과 · H | 서비스 거부, 명령 유실, 텔레메트리 유실, 예정된 운용 시간대 놓침, 순서가 어긋난 처리, 워치독 작동, 상태 데이터 적체에 따른 자율 시스템의 보호 모드 진입. 원문의 “missed windows”는 정해진 기회나 시간대를 놓치는 현상을 뜻한다. |
| [1문단 4문장](https://sparta.aerospace.org/technique/EX-0013/) | 2차 영향 · H | 처리 장치·소프트웨어의 높은 가동 부하와 관련된 전력·열 부담, 재시도에 따른 저장 공간 점유 증가, 메시지 지연에 따른 제어 루프의 동작 타이밍 흔들림. 공간이 차오르는 현상과 완전 고갈, 타이밍 흔들림과 제어 불능을 각각 구별한다. |
| [1문단 5문장](https://sparta.aerospace.org/technique/EX-0013/) | 영향의 크기를 바꾸는 맥락 | 운용 여유가 작은 구간에는 영향이 커질 수 있다. 이를 모든 플러딩의 필수 모드·시점으로 넣지 않는다. |
| [EX-0013.01 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0013/01/) · [EX-0013.02 · 1문단 1~2문장](https://sparta.aerospace.org/technique/EX-0013/02/) | 선행 반례와 중첩 | .01에서는 유효한 입력을 처리하면서 자원이 소모된다. .02의 RF 간섭 사례는 재밍 정의와 겹칠 수 있다(**M · 같은 사건일 수 있음**). 어느 쪽도 별도 재밍이 먼저 발생해야 한다는 근거를 제공하지 않는다. |

결과 표시는 명령·텔레메트리 전달, 시점, 저장 공간, 전력·열, 제어 동작, 운용 모드 중 **어느 대상에서 어떤 변화가 있었는지**에 맞춰 나눈다. 보호 모드 진입은 직접 서술된 가능성이다. 그것을 Safe로 부르려면 임무의 모드 정의가 맞아야 하고, 의도적 모드 조작으로 분류하려면 별도 근거가 있어야 한다. 결과나 피해에 붙일 현행 Impact ID가 없어도 원문에 있는 결과는 남긴다.

### EX-0014 Spoofing · 사전 도청 가설

상위 Description의 1문장은 신뢰되는 입력의 위조를 설명하고, 3문장은 서로 다른 입력 경로를 든다. **도청 이력이 있어야 한다는 문장은 확인되지 않았다.** 2·4문장은 가능한 결과로 상태 전환, 추정·보정값의 편향, 텔레메트리·과학 자료에 걸친 영향 등을 든다. 원문이 제시한 결과 중 해당 사례에 나타난 항목만 표시한다. 하위 다섯 설명도 같은 기준으로 확인했다. [EX-0014 · Description](https://sparta.aerospace.org/technique/EX-0014/)

| 하위 기법 | Description에서 확인한 구분 |
| --- | --- |
| [EX-0014.01 · Time Spoof · 1문단 2문장](https://sparta.aerospace.org/technique/EX-0014/01/) | 처리 기능이 사용하는 시각이 달라지는 경우다. 설명이 사전 통신 수집을 요구하지 않는다. |
| [EX-0014.02 · Bus Traffic Spoofing · 1문단 1~2문장](https://sparta.aerospace.org/technique/EX-0014/02/) | 버스에서 메시지의 출처가 다르게 받아들여지는 사례다. 원문에 등장하는 메시지 특성만으로 그 정보가 도청으로 확보됐다고 단정할 수 없다. |
| [EX-0014.03 · Sensor Data · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0014/03/) | 지어내거나 편향된 측정값을 정상 측정으로 받아들이는 사례다. 통신을 도청한 선행 사건을 가정하지 않아도 원문 설명이 성립한다. |
| [EX-0014.04 · PNT Spoofing · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0014/04/) | 항법 해에 거짓 상태가 반영되는 경우다. 이전 통신 수집은 필수 조건으로 적혀 있지 않다. |
| [EX-0014.05 · Ballistic Missile Spoof · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0014/05/) | 감시·추적 대상이 잘못 식별되는 사례다. 도청이 필요하다는 서술은 없다. |

**정보가 있었다는 사실과 정보를 얻은 방법을 구분한다.** REC-0003은 통신 정보가 여러 후속 활동에 도움이 될 수 있다고 서술한다. REC-0005는 임무 통신을 수집하는 행위를 정의한다. 특정 사건에서 도청을 스푸핑의 선행 단계로 표시하려면 앞서 수집한 자료가 뒤 사건에서 실제 사용됐다는 근거가 필요하다. 반면 EX-0001 Replay의 정의에는 “previously captured traffic”이 명시돼 있다. 이전 자료가 필요하다는 이 근거도 매번 같은 주체가 REC-0005를 수행했다는 뜻은 아니다. [REC-0003 · 1문단 5문장](https://sparta.aerospace.org/technique/REC-0003/) · [REC-0005 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0005/) · [EX-0001 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0001/)

<a id="impact-audit"></a>

## 현행 Impact 8개를 각각 대조한 결과

**‘연결’은 두 가지 질문으로 나눠야 한다.** ① ‘이 기법에서 서술한 사건을 어떤 Impact 메커니즘으로 분류하는가?’에는 같은 사건에 대한 대응이 들어간다. ② ‘A가 발생한 뒤 B라는 별도 사건이 발생하는가?’에는 서로 구분되는 변화와 순서의 근거가 필요하다. 아래는 첫 번째 질문에 대한 정의 대조다. SPARTA가 공식 선후 간선을 제공했다는 표시는 아니다.

### 현행 IMP-0007~0014 · 8개 모두 대응 사례 확인

현행 여덟 Description의 예시 표에는 모두 **Collect, Pivot, Subvert, Seize, Disable** 다섯 Vector가 나온다. 이는 각 메커니즘을 서로 다른 목적에 적용한 예시다. 다섯 단계가 순차 진행한다거나 모든 기법에 여덟 Impact가 함께 적용된다는 뜻은 아니다. [SPARTA의 현행 Impact 예시 표](https://sparta.aerospace.org/technique/IMP-0007/)

| Impact | 대응하는 기법과 범위 | 앞 기법과 Impact 정의의 원문 |
| --- | --- | --- |
| **IMP-0007 · 기존 기능 오용** | **EXF-0001** · 기존 자료 재생·송신 기능을 원래 목적 밖에서 사용하는 사례다. 기능이 새로 추가됐거나 고장 나야 하는 것은 아니다. | “recorder playbacks” [EXF-0001 · 1문단 2문장](https://sparta.aerospace.org/technique/EXF-0001/) · “induces legitimate transmissions” [EXF-0001 · 1문단 3문장](https://sparta.aerospace.org/technique/EXF-0001/)<br>“function may operate exactly as designed” [IMP-0007 · 1문단 3문장](https://sparta.aerospace.org/technique/IMP-0007/) |
| **IMP-0008 · 상태·모드 조작** | **DE-0005** · Safe 상태를 의도적으로 유발한 경우다. 이미 Safe인 동안 활동했다는 사실만 있으면 모드 조작은 입증되지 않는다. | “deliberately inducing it” [DE-0005 · 1문단 3문장](https://sparta.aerospace.org/technique/DE-0005/)<br>“force an unauthorized transition” [IMP-0008 · 1문단 2문장](https://sparta.aerospace.org/technique/IMP-0008/) |
| **IMP-0009 · 설정 조작** | **EX-0012.02** · 분배 동작을 결정하는 표를 바꾸고 처리 코드는 그대로 두는 사례다. 실제로 오배송됐는지와 무관하게 설정 변경 자체를 분류할 수 있다. | “changing the lookup tables” [EX-0012.02 · 1문단 5문장](https://sparta.aerospace.org/technique/EX-0012/02/)<br>“authoritative, non-executable settings” [IMP-0009 · 1문단 1문장](https://sparta.aerospace.org/technique/IMP-0009/) |
| **IMP-0010 · 데이터 조작** | **DE-0003.08** · 저장된 명령 이력의 항목 자체를 수정·삭제한다. 이력을 전달하는 경로만 바뀐 경우와 구별한다. | “editing or pruning these artifacts” [DE-0003.08 · 1문단 2문장](https://sparta.aerospace.org/technique/DE-0003/08/)<br>“deliberate alteration of information” [IMP-0010 · 1문단 1문장](https://sparta.aerospace.org/technique/IMP-0010/) |
| **IMP-0011 · 명령·데이터 흐름 조작** | **EX-0012.02** · 동일한 표 변경 사례에서도 명령이 실제로 누락되거나 잘못 전달된 결과가 이 정의에 대응한다. 표를 바꾼 사실만으로 실제 전달 결과를 채우지 않는다. | “commands can be misdelivered” [EX-0012.02 · 1문단 3문장](https://sparta.aerospace.org/technique/EX-0012/02/)<br>“at the wrong time or destination” [IMP-0011 · 1문단 3문장](https://sparta.aerospace.org/technique/IMP-0011/) |
| **IMP-0012 · SW·펌웨어·프로그래머블 로직 조작** | **EX-0004** · 실행되는 부팅 이미지를 교체·수정한 경우다. 같은 Description의 부팅 설정 비트만 바꾼 사례에는 이 근거를 적용할 수 없다. | “replacing or patching boot images” [EX-0004 · 1문단 3문장](https://sparta.aerospace.org/technique/EX-0004/)<br>“the implementation itself changes” [IMP-0012 · 1문단 4문장](https://sparta.aerospace.org/technique/IMP-0012/) |
| **IMP-0013 · 자원 고갈·경합** | **EX-0013.01** · 유효 형식의 명령을 처리하는 데 한정된 자원이 소모되는 사례다. 단순히 트래픽이 늘었다는 사실과 정상 작업의 가용 자원이 줄었다는 사실을 구별한다. | “burns scarce resources honoring them” [EX-0013.01 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0013/01/)<br>“Exhaustion reduces the available capacity” [IMP-0013 · 1문단 2문장](https://sparta.aerospace.org/technique/IMP-0013/) |
| **IMP-0014 · 시각·동기 조작** | **DE-0003.09** · 기체의 기준 시각 자체가 달라져 기록 사이의 시간 관계가 어긋난다. 정상 시계에서 패킷만 늦게 도착한 경우는 이 정의에 해당하지 않는다. | “biases the spacecraft’s authoritative time” [DE-0003.09 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0003/09/)<br>“uses an altered sense of time” [IMP-0014 · 1문단 4문장](https://sparta.aerospace.org/technique/IMP-0014/) |

**같은 사건을 두 번 세지 않는 예.** EX-0012.02에서 내부 라우팅 표를 바꾼 사건 자체가 **IMP-0009 설정 조작**에 해당한다. 그 뒤 명령이 잘못 전달됐다면, 그 별도의 결과를 **IMP-0011 흐름 조작**으로도 분류할 수 있다. 표 변경만 확인되고 잘못 전달된 명령이나 전달 경로 변경이 확인되지 않았다면, ‘명령 오배송 발생’은 보류한다. [EX-0012.02 Description](https://sparta.aerospace.org/technique/EX-0012/02/)

**VCC 예시의 판정.** DE-0003.01에서 보고되는 카운터 값 자체가 의도적으로 달라진 사례는 IMP-0010의 데이터 조작으로도 분류할 수 있다(**H · 같은 사건의 분류**). 이어 지상 화면에서 값이 낮거나 일정하게 보일 수 있다(**H · 가능한 관측 결과**). 표시값만 보고 선행 행위나 두 번째 기법의 실행을 확정할 수 없다. 아래 문장에서 각각 보고 필드, 화면의 변화, 데이터 조작의 정의를 대조했다. “telemetry field that reports the VCC”, “ground displays show a lower or steady count” [DE-0003.01 · 1문단 3문장](https://sparta.aerospace.org/technique/DE-0003/01/) · “deliberate alteration of information” [IMP-0010 · 1문단 1문장](https://sparta.aerospace.org/technique/IMP-0010/)

## 2. 행위 뒤에 나타날 수 있는 영향

앞 기법의 문장은 **무엇이 어떻게 달라지는지**를 직접 설명한다. 뒤의 Impact ID는 그 결과를 SPARTA 정의와 대조해 붙였다. 원문이 두 ID의 공식 연결을 선언한 것으로 읽지 않는다. 같은 Impact에 여러 행이 대응하므로 뒤 기법의 원문은 바로 아래 표에 한 번씩 실었다.

| 기법과 방향 | 앞뒤에서 확인할 변화 | 적용 범위 | 앞 기법의 원문 · 뒤 기법의 정의 |
| --- | --- | --- | --- |
| **EX-0012.02 → IMP-0011** | 내부 경로 매핑 변경 뒤 명령이 다른 곳에 도착하거나 누락·중복될 수 있다. | 매핑만 달라졌다면 확인된 것은 설정 변경까지다. 해당 흐름의 전달 결과가 달라진 경우를 구분한다. | <a id="src-ex-0012-02"></a>“commands can be misdelivered, dropped, duplicated, or routed through unintended paths” [EX-0012.02 · 1문단 3문장](https://sparta.aerospace.org/technique/EX-0012/02/)<br>[IMP-0011 정의](#def-imp-0011) |
| **EX-0012.04 → IMP-0011** | 구독 매핑 변경 뒤 구독하던 처리 요소에 상태·센서 메시지가 더 이상 도착하지 않을 수 있다. | 같은 메시지와 같은 구독자를 기준으로 한다. 표 편집 기록만으로 미수신까지 확정할 수 없다. | <a id="src-ex-0012-04"></a>“critical consumers stop receiving health or sensor messages” [EX-0012.04 · 1문단 3문장](https://sparta.aerospace.org/technique/EX-0012/04/)<br>[IMP-0011 정의](#def-imp-0011) |
| **DE-0003.06 → IMP-0011** | 텔레메트리 전송 모드·설정 변경 뒤 패킷이 다른 가상 채널로 전달될 수 있다. | 원문에 열거된 결과 중 채널 재지정 사례다. 화면에 표시되는 항목이 줄었다는 사실만으로 전달 경로 변경을 단정할 수 없다. | <a id="src-de-0003-06"></a>“redirecting packets to alternate virtual channels” [DE-0003.06 · 1문단 3문장](https://sparta.aerospace.org/technique/DE-0003/06/)<br>[IMP-0011 정의](#def-imp-0011) |
| **EX-0013.02 → IMP-0011** | 내부 버스에서 잘못 전달된 트래픽이 몰린 뒤 정상 메시지의 순서가 바뀔 수 있다. | 통신량 증가에 이어 정상 메시지 순서까지 달라진 사례에 해당한다. 도착 순서 변화가 확인되더라도 위성 기준 시계의 변화까지 의미하지는 않는다. | <a id="src-ex-0013-02"></a>“reduce effective bandwidth and reorder legitimate messages” [EX-0013.02 · 1문단 3문장](https://sparta.aerospace.org/technique/EX-0013/02/)<br>[IMP-0011 정의](#def-imp-0011) |
| **EX-0012.05 → IMP-0013** | 스케줄 설정값이 바뀐 뒤 일부 작업이 프로세서 코어를 독점할 수 있다. | 다른 정상 작업이 필요할 때 코어를 쓸 수 없게 된 자원 경합을 가리킨다. 설정값 변경이나 일시적인 지연만으로는 범위를 확정할 수 없다. | <a id="src-ex-0012-05"></a>“low-priority maintenance tasks monopolize cores due to mis-set periods” [EX-0012.05 · 1문단 5문장](https://sparta.aerospace.org/technique/EX-0012/05/)<br>[IMP-0013 정의](#def-imp-0013) |
| **DE-0010 → IMP-0010** | 유한한 탑재 로그 버퍼가 소진된 뒤, 이미 저장된 이벤트가 다운링크 전에 덮어써질 수 있다. | 버퍼 사용량과 기존 기록 소실은 서로 다른 사실이다. 기존 이벤트가 보존된 경우에는 이 정보 소실 관계가 성립하지 않는다. | <a id="src-de-0010"></a>“so incriminating events are overwritten before they can be downlinked” [DE-0010 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0010/)<br>[IMP-0010 정의](#def-imp-0010) |
| **EX-0012.12 → IMP-0010** | 시각 기준의 변화가 타임스탬프를 가진 탑재체 데이터의 손상으로 이어질 수 있다. | 탑재체 데이터 자체에 잘못된 시간 정보가 반영된 경우를 가리킨다. 데이터가 온전하고 지상 화면에서만 잘못 표시된 경우는 별도다. | <a id="src-ex-0012-12"></a>“corrupting timestamped payload data” [EX-0012.12 · 1문단 3문장](https://sparta.aerospace.org/technique/EX-0012/12/)<br>[IMP-0010 정의](#def-imp-0010) |
| **EX-0012.08 → IMP-0008** | 자세제어 설정 변경 뒤 불필요한 운용 모드 전환이 발생할 수 있다. | 원문은 Safe 진입을 유발하는 조건과 실제 모드 전환을 구별한다. 어떤 모드로 전환됐는지는 해당 사례에서 확인한다. | <a id="src-ex-0012-08"></a>“altered sun-point entry criteria cause unnecessary mode switches” [EX-0012.08 · 1문단 3문장](https://sparta.aerospace.org/technique/EX-0012/08/) · <a id="src-ex-0012-08-safe"></a>“abrupt safing triggers” [EX-0012.08 · 1문단 2문장](https://sparta.aerospace.org/technique/EX-0012/08/)<br>[IMP-0008 정의](#def-imp-0008) |
| **EX-0013 ⇢ IMP-0008 (조건부 분류)** | 처리되지 못한 상태 데이터가 쌓인 뒤 자율 제어가 보호 모드에 들어갈 수 있다. | 원문 표현은 ‘보호 모드’다. 해당 위성의 모드 정의를 확인한 경우에만 SATVAL의 Safe와 대응시킨다. 자동 보호 동작만으로 의도적인 모드 조작을 확정할 수 없다. | <a id="src-ex-0013"></a>“autonomy entering protective modes due to backlogged health data” [EX-0013 · 1문단 3문장](https://sparta.aerospace.org/technique/EX-0013/)<br>[IMP-0008 정의](#def-imp-0008) |

| 도착점 | 결과를 구분하는 기준 | Impact Description 근거 |
| --- | --- | --- |
| <a id="def-imp-0011"></a>**IMP-0011 · 명령·데이터 흐름 변경** | 전달 여부, 도착 시점·목적지 또는 순서가 달라졌는지 본다. | <a id="src-imp-0011"></a>“prevent traffic from arriving, cause it to arrive at the wrong time or destination, or change its sequence” [IMP-0011 · 1문단 3문장](https://sparta.aerospace.org/technique/IMP-0011/) |
| <a id="def-imp-0013"></a>**IMP-0013 · 자원 고갈·경합** | 정상 기능이 필요한 순간에 자원을 확보할 수 있었는지 본다. | <a id="src-imp-0013"></a>“Contention prevents legitimate functions from obtaining the resource when needed” [IMP-0013 · 1문단 3문장](https://sparta.aerospace.org/technique/IMP-0013/) |
| <a id="def-imp-0010"></a>**IMP-0010 · 데이터 변경** | 저장 또는 처리하는 정보 자체가 변조·억제·삭제·손상됐는지 본다. | <a id="src-imp-0010"></a>“falsify, suppress, replace, delete, or corrupt this information” [IMP-0010 · 1문단 3문장](https://sparta.aerospace.org/technique/IMP-0010/) |
| <a id="def-imp-0008"></a>**IMP-0008 · 실제 상태·모드 변경** | 실제 운영 상태가 바뀌었는지 본다. | [IMP-0008 · 실제 상태에 관한 원문](#src-imp-0008) |

### 실제 상태 전환과 후속 관측을 잇는 경우

| 관련 기법 | 두 설명을 대조한 해석 | 양쪽 근거 |
| --- | --- | --- |
| **IMP-0008 ⇢ REC-0007**<br>실제 Safe 전환 ⇢ 전환 징후 관측 | **두 설명을 대조한 해석.** IMP-0008의 여러 상태 전환 중 실제로 Safe에 진입한 경우만 해당한다. 뒤 기법은 이미 진입한 상태의 징후를 관찰한다. 정상 고장 대응으로도 Safe에 진입할 수 있으므로 징후만 보고 앞 기법을 역추론할 수 없다. | <a id="src-imp-0008"></a>“It applies when the actual operating condition changes” [IMP-0008 · 1문단 4문장](https://sparta.aerospace.org/technique/IMP-0008/)<br><a id="src-rec-0007"></a>“has entered a safed or survival configuration” [REC-0007 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0007/) |

## 3. Impact의 정의와 혼동하기 쉬운 관계

비-IMP끼리 비교한 반대 방향·중복 분류 사례는 [1절의 비교표](#non-impact-hold)에 있다. 아래 두 쌍은 서로 다른 Impact를 가르는 정의상의 경계다.

| 관련 기법 | 판정과 이유 | 양쪽 근거 |
| --- | --- | --- |
| **IMP-0008 / IMP-0010** | **실제 상태와 보고값 구분.** 실제 위성은 Operational인데 보고값만 Safe로 바뀌었다면 원문은 데이터 변경으로 분류한다. 이 관측으로 실제 모드 전환이라는 선행 사건을 추가할 수 없다. | <a id="src-imp-0008-report"></a>“Falsifying only the reported state is instead Data Manipulation” [IMP-0008 · 1문단 5문장](https://sparta.aerospace.org/technique/IMP-0008/)<br>[IMP-0010 정의](#def-imp-0010) |
| **IMP-0014 / IMP-0011** | **시계와 전달 지연 구분.** 위성의 시간 기준이 유지되고 패킷 전달만 늦었다면 원문은 흐름 변경으로 분류한다. 패킷이 늦었다는 기록만으로 그 전에 시계가 바뀌었다고 추론할 수 없다. | <a id="src-imp-0014"></a>“Delaying traffic without changing the system’s time basis is Command and Data Flow Manipulation” [IMP-0014 · 1문단 7문장](https://sparta.aerospace.org/technique/IMP-0014/)<br>[IMP-0011 정의](#def-imp-0011) |

## 4. SATVAL 화면 예시 · 실제 모드와 관측 시점

| 시점 | 확인된 사실 | 표시할 관계 |
| --- | --- | --- |
| 시점 1 | 위성 A 자세제어 설정이 변경됐다. | EX-0012.08에 해당하는 사건을 기록한다. 위성의 Mode는 별도 값으로 유지한다. |
| 시점 2 | A가 그 변경의 결과로 실제 Safe에 진입했다는 운용 기록이 있다. | ‘설정 변경 → 실제 모드 전환’을 표시할 수 있다. 의도적 모드 조작까지 확인된 경우 IMP-0008로 분류한다. |
| 시점 3 | 같은 A의 다운링크 자료에서 누군가 해당 전환의 징후를 관찰했다는 기록도 있다. | REC-0007에 해당하는 관측을 별도 사건으로 표시한다. 시점 2와 3이 같은 전환임을 확인하면 두 사건을 연결할 수 있다. |

이 예에서 시점 3의 비콘만 확인됐다면 알 수 있는 것은 **Safe를 가리키는 보고가 관찰됐다**는 데까지다. 그 보고 하나로 A의 실제 Mode나 시점 1의 원인을 거꾸로 채우지 않는다. [자세제어 변경 근거](#src-ex-0012-08) · [실제 상태와 보고값의 구분](#src-imp-0008-report) · [관측 대상이 되는 징후](#src-rec-0007-obs)

<a id="coverage"></a>

## 현행 ID별 검토 기록 · 220개

아래에는 Impact 이외의 **212개 ID를 각각 한 행**에 적었다. 각 행의 마지막 열은 실제 Description에서 확인한 짧은 식별 구절이다. 가운데 열은 해당 기법의 범위와 결과 판정 시 유의할 점을 한국어로 정리한 것이다. 별도의 선후 관계를 증명한 행은 1~2절, Impact 정의와 대조한 사례는 [현행 8개 Impact 대조표](#impact-audit)에서 확인할 수 있다. ‘본문 검토’와 ‘다른 모든 ID에 대한 방향 검증’은 다른 작업이다.

[REC 36개](#audit-rec) · [RD 20개](#audit-rd) · [IA 29개](#audit-ia) · [EX 60개](#audit-ex) · [PER 7개](#audit-per) · [DE 33개](#audit-de) · [LM 8개](#audit-lm) · [EXF 19개](#audit-exf) · [IMP 8개](#impact-audit)

<a id="audit-rec"></a>

### REC · 정보 수집 (36개)

| 기법 | Description에서 확인한 범위 | 식별 구절과 위치 |
| --- | --- | --- |
| **REC-0001** · Gather Spacecraft Design Information | 설계 자료와 운영 환경을 파악하는 단계다. 설계도 수집만으로 기체 상태 변경을 판정할 수 없다. | “supporting ecosystem” [REC-0001 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0001/) |
| **REC-0001.01** · Software Design | 비행·지상 SW 설계를 조사한다. 구현이 실제 변경됐는지는 별도 사실이다. | “flight and ground software” [REC-0001.01 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0001/01/) |
| **REC-0001.02** · Firmware | 펌웨어와 장치 구성을 식별하는 활동이다. | “Firmware intelligence” [REC-0001.02 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0001/02/) |
| **REC-0001.03** · Cryptographic Algorithms | 키·인증 정책 조사와 그 정책의 변경을 구별한다. | “key types and lifecycles” [REC-0001.03 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0001/03/) |
| **REC-0001.04** · Data Bus | 버스 역할과 구성을 조사한다. 통신 흐름 변경은 별도 사건이다. | “controller roles” [REC-0001.04 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0001/04/) |
| **REC-0001.05** · Thermal Control System | 열제어 설계와 운용 범위가 조사 대상이다. | “thermal architecture” [REC-0001.05 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0001/05/) |
| **REC-0001.06** · Maneuver & Control | 기동·항법 설계를 알아내는 활동이다. 기동 실행의 증거는 아니다. | “guidance, navigation, and control” [REC-0001.06 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0001/06/) |
| **REC-0001.07** · Payload | 탑재체 모드·데이터 경로에 관한 지식을 수집한다. | “payload type” [REC-0001.07 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0001/07/) |
| **REC-0001.08** · Power | 전력 설계와 운용 특성을 조사한다. 자원 고갈까지 뜻하지 않는다. | “generation, storage, distribution” [REC-0001.08 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0001/08/) |
| **REC-0001.09** · Fault Management | 고장 대응 설계에 대한 정보와 실제 고장·Safe 진입을 구별한다. | “off-nominal states” [REC-0001.09 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0001/09/) |
| **REC-0002** · Gather Spacecraft Descriptors | 위성·임무의 식별 및 운용 정보를 종합한다. | “spacecraft and mission” [REC-0002 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0002/) |
| **REC-0002.01** · Identifiers | 여러 자료에서 같은 비행체를 식별하는 작업이다. | “uniquely tag the vehicle” [REC-0002.01 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0002/01/) |
| **REC-0002.02** · Organization | 기관·담당 역할 파악과 시스템 변경은 별개다. | “prime and subcontractors” [REC-0002.02 · 1문단 2문장](https://sparta.aerospace.org/technique/REC-0002/02/) |
| **REC-0002.03** · Operations | 운용 주기를 수집한다. 자료 출처가 일치하는 관측 관계는 1절에 있다. | “daily/weekly activity rhythms” [REC-0002.03 · 1문단 2문장](https://sparta.aerospace.org/technique/REC-0002/03/) |
| **REC-0003** · Gather Spacecraft Communications Information | 통신 구조에 대한 조사다. 실제 송수신 장애를 입증하지 않는다. | “networking posture” [REC-0003 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0003/) |
| **REC-0003.01** · Communications Equipment | 통신 장비의 종류와 운용 특성을 조사한다. | “space and ground RF equipment” [REC-0003.01 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0003/01/) |
| **REC-0003.02** · Commanding Details | 명령의 생성·승인·전달 절차를 알아낸다. | “commands are formed” [REC-0003.02 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0003/02/) |
| **REC-0003.03** · Mission-Specific Channel Scanning | 특정 임무 채널 식별과 해당 채널의 변경을 구별한다. | “mission-specific channels” [REC-0003.03 · 1문단 2문장](https://sparta.aerospace.org/technique/REC-0003/03/) |
| **REC-0003.04** · Valid Credentials | 인증 자격에 관한 정보가 대상이다. 위성 기능 행사까지 확정되지 않는다. | “as a legitimate actor” [REC-0003.04 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0003/04/) |
| **REC-0004** · Gather Launch Information | 발사 일정·참여기관에 관한 정보 수집이다. | “launch intelligence” [REC-0004 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0004/) |
| **REC-0004.01** · Flight Termination | 발사 안전 기능의 설계 조사와 실제 작동을 구별한다. | “range safety function” [REC-0004.01 · 1문단 2문장](https://sparta.aerospace.org/technique/REC-0004/01/) |
| **REC-0005** · Eavesdropping | 통신 관측을 후속 분석에 이용할 수 있다. 1절에서 그 문장을 대조했다. | “capture mission communications” [REC-0005 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0005/) |
| **REC-0005.01** · Uplink Intercept Eavesdropping | 업링크 관찰로 명령 형식을 파악하는 사례다. 수동 관측은 전달 변경과 구분한다. | “command path” [REC-0005.01 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0005/01/) |
| **REC-0005.02** · Downlink Intercept | 다운링크 자료를 수집한다. 같은 위성의 Safe 징후 판독은 조건부 관계다. | “housekeeping telemetry” [REC-0005.02 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0005/02/) |
| **REC-0005.03** · Proximity Operations | 근접 관측 사례다. 관찰 거리만으로 기체의 변화가 증명되지 않는다. | “observe emissions” [REC-0005.03 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0005/03/) |
| **REC-0005.04** · Active Scanning (RF/Optical) | 응답을 유도하는 조사와 실제 기능 손상을 구별한다. | “identifiable responses” [REC-0005.04 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0005/04/) |
| **REC-0006** · Gather FSW Development Information | 비행 SW 개발·배포 절차의 조사다. | “built, tested, signed” [REC-0006 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0006/) |
| **REC-0006.01** · Development Environment | 빌드 환경 조사다. 비행 산출물 자체의 변경은 별도 확인이 필요하다. | “flight builds” [REC-0006.01 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0006/01/) |
| **REC-0006.02** · Security Testing Tools | 보안 시험·검증 범위를 조사한다. | “regression suites” [REC-0006.02 · 1문단 3문장](https://sparta.aerospace.org/technique/REC-0006/02/) |
| **REC-0007** · Monitor for Safe-Mode Indicators | Safe 징후를 관찰한다. 위성의 실제 모드와 그 원인을 역추론하지 않는다. | “survival configuration” [REC-0007 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0007/) |
| **REC-0008** · Gather Supply Chain Information | 공급망의 생애주기와 인계 관계를 조사한다. | “on-orbit sustainment” [REC-0008 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0008/) |
| **REC-0008.01** · Hardware Recon | 부품 이력과 검사 자료가 조사 대상이다. | “test histories” [REC-0008.01 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0008/01/) |
| **REC-0008.02** · Software Recon | SW 공급 체계가 조사 대상이다. | “software factory” [REC-0008.02 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0008/02/) |
| **REC-0008.03** · Known Vulnerabilities | 알려진 문제와 구성품을 대조한다. 실제 피해의 증거는 아니다. | “discovered component and software versions” [REC-0008.03 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0008/03/) |
| **REC-0008.04** · Business Relationships | 조달·운영 관계 조사다. 자산에 미친 영향은 별도 사실이다. | “contractual and operational relationships” [REC-0008.04 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0008/04/) |
| **REC-0009** · Gather Mission Information | 임무 운용 개념과 우선순위를 파악한다. | “CONOPS-level portrait” [REC-0009 · 1문단 1문장](https://sparta.aerospace.org/technique/REC-0009/) |

<a id="audit-rd"></a>

### RD · 자원 준비 (20개)

| 기법 | Description에서 확인한 범위 | 식별 구절과 위치 |
| --- | --- | --- |
| **RD-0001** · Acquire Infrastructure | 활동을 위한 인프라 준비와 위성에서 관측된 결과를 구별한다. | “Infrastructure spans” [RD-0001 · 1문단 2문장](https://sparta.aerospace.org/technique/RD-0001/) |
| **RD-0001.01** · Ground Station Equipment | 지상 통신 장비를 확보한다. 임무 위성이 영향을 받았다는 뜻은 아니다. | “RF ground stack” [RD-0001.01 · 1문단 1문장](https://sparta.aerospace.org/technique/RD-0001/01/) |
| **RD-0001.02** · Commercial Ground Station Services | 상업 지상 서비스를 이용할 수 있게 되는 단계다. | “commercial ground networks” [RD-0001.02 · 1문단 1문장](https://sparta.aerospace.org/technique/RD-0001/02/) |
| **RD-0001.03** · Spacecraft | 자체 비행체 또는 호스티드 탑재체라는 자원을 확보한다. | “hosted payload” [RD-0001.03 · 1문단 1문장](https://sparta.aerospace.org/technique/RD-0001/03/) |
| **RD-0001.04** · Launch Facility | 발사 시설·발사 접근권 확보가 대상이다. | “access to orbit” [RD-0001.04 · 1문단 3문장](https://sparta.aerospace.org/technique/RD-0001/04/) |
| **RD-0002** · Compromise Infrastructure | 이미 존재하는 인프라를 취하는 단계다. 영향의 대상 자산을 구별해야 한다. | “existing infrastructure” [RD-0002 · 1문단 1문장](https://sparta.aerospace.org/technique/RD-0002/) |
| **RD-0002.01** · Mission-Operated Ground System | 대상은 임무 소유 지상 시스템이다. 지상과 탑재 자산을 구분한다. | “mission’s own ground system” [RD-0002.01 · 1문단 1문장](https://sparta.aerospace.org/technique/RD-0002/01/) |
| **RD-0002.02** · 3rd Party Ground System | 제3자 지상 인프라의 상태와 임무 위성의 상태는 별개다. | “Third-party networks” [RD-0002.02 · 1문단 1문장](https://sparta.aerospace.org/technique/RD-0002/02/) |
| **RD-0002.03** · 3rd-Party Spacecraft | 다른 운영자의 위성이 대상이다. 임무 위성과 혼동하지 않는다. | “another operator’s spacecraft” [RD-0002.03 · 1문단 1문장](https://sparta.aerospace.org/technique/RD-0002/03/) |
| **RD-0003** · Obtain Cyber Capabilities | 디지털 역량 확보는 준비에 해당한다. | “when operations begin” [RD-0003 · 1문단 1문장](https://sparta.aerospace.org/technique/RD-0003/) |
| **RD-0003.01** · Exploit/Payload | 도구를 확보한 것과 임무 환경에서 효과가 나타난 것을 구별한다. | “obtain or adapt” [RD-0003.01 · 1문단 1문장](https://sparta.aerospace.org/technique/RD-0003/01/) |
| **RD-0003.02** · Cryptographic Keys | 암호 자료 확보를 다룬다. 자료 자체의 변경을 의미하지 않는다. | “cryptographic material” [RD-0003.02 · 1문단 1문장](https://sparta.aerospace.org/technique/RD-0003/02/) |
| **RD-0004** · Stage Capabilities | 실행 전 준비가 중심이다. | “Before execution” [RD-0004 · 1문단 1문장](https://sparta.aerospace.org/technique/RD-0004/) |
| **RD-0004.01** · Identify/Select Delivery Mechanism | 전달 경로 선택과 실제 전달을 구분한다. | “delivery mechanism” [RD-0004.01 · 1문단 5문장](https://sparta.aerospace.org/technique/RD-0004/01/) |
| **RD-0004.02** · Upload Exploit/Payload | 준비된 자료의 배치가 중심이다. 위성에서 활성화됐는지는 별도다. | “Having chosen a path” [RD-0004.02 · 1문단 1문장](https://sparta.aerospace.org/technique/RD-0004/02/) |
| **RD-0005** · Obtain Non-Cyber Capabilities | 비사이버 역량의 확보를 다룬다. 실제 피해와는 시점이 다르다. | “non-cyber counterspace means” [RD-0005 · 1문단 1문장](https://sparta.aerospace.org/technique/RD-0005/) |
| **RD-0005.01** · Launch Services | 발사 서비스 확보에 관한 항목이다. | “launch services” [RD-0005.01 · 1문단 1문장](https://sparta.aerospace.org/technique/RD-0005/01/) |
| **RD-0005.02** · Non-Kinetic Physical ASAT | 비접촉 수단의 확보를 다룬다. 사용이나 피해는 별도 사건이다. | “without contact” [RD-0005.02 · 1문단 1문장](https://sparta.aerospace.org/technique/RD-0005/02/) |
| **RD-0005.03** · Kinetic Physical ASAT | 물리적 수단을 갖추는 것과 대상의 실제 손상을 구분한다. | “space or ground elements” [RD-0005.03 · 1문단 1문장](https://sparta.aerospace.org/technique/RD-0005/03/) |
| **RD-0005.04** · Electronic ASAT | 전자적 역량의 확보를 다룬다. 가능한 영향과 발생한 영향을 구별한다. | “usually transient” [RD-0005.04 · 1문단 2문장](https://sparta.aerospace.org/technique/RD-0005/04/) |

<a id="audit-ia"></a>

### IA · 최초 접근 (29개)

| 기법 | Description에서 확인한 범위 | 식별 구절과 위치 |
| --- | --- | --- |
| **IA-0001** · Compromise Supply Chain | 공급 단계의 변경과 비행 중 활성화 시점을 분리한다. | “before the spacecraft ever flies” [IA-0001 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0001/) |
| **IA-0001.01** · Software Dependencies & Development Tools | 빌드 도구·의존성과 실제 생성된 산출물을 구분한다. | “flight binaries” [IA-0001.01 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0001/01/) |
| **IA-0001.02** · Software Supply Chain | 배포물이 코드인지 운용 데이터인지에 따라 결과 분류가 달라진다. | “software delivered” [IA-0001.02 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0001/02/) |
| **IA-0001.03** · Hardware Supply Chain | 납품 전 하드웨어·프로그래머블 로직 변경 사례다. | “prior to delivery” [IA-0001.03 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0001/03/) |
| **IA-0002** · Compromise Software Defined Radio | 무선장치 구현·설정과 그 뒤에 관측되는 통신 결과를 나눌 수 있다. | “SDR-based transceivers” [IA-0002 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0002/) |
| **IA-0003** · Crosslink via Compromised Neighbor | 서로 다른 위성 사이의 관계다. 두 위성의 상태를 합치지 않는다. | “inter-satellite links” [IA-0003 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0003/) |
| **IA-0004** · Secondary/Backup Communication Channel | 예비 경로의 존재와 그 경로로 실제 전환된 사건을 구분한다. | “alternative paths” [IA-0004 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0004/) |
| **IA-0004.01** · Ground Station | 예비 지상 구간의 역할이 주된 범위다. | “backup ground segment” [IA-0004.01 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0004/01/) |
| **IA-0004.02** · Receiver | 위성의 보조 수신 경로가 대상이다. | “RF receive path” [IA-0004.02 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0004/02/) |
| **IA-0005** · Rendezvous & Proximity Operations | 근접과 실제 접속을 별도로 판단한다. | “Contact itself” [IA-0005 · 1문단 5문장](https://sparta.aerospace.org/technique/IA-0005/) |
| **IA-0005.01** · Compromise Emanations | 방출 신호로부터의 관찰이다. 신호 관찰만으로 데이터 변경이 입증되지 않는다. | “unintentional emissions” [IA-0005.01 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0005/01/) |
| **IA-0005.02** · Docked Vehicle / OSAM | 서비스 중 연결된 인터페이스의 신뢰 관계를 설명한다. | “creates a high-trust bridge” [IA-0005.02 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0005/02/) |
| **IA-0005.03** · Proximity Grappling | 물리적 접촉과 논리적 연결은 서로 다른 사실이다. | “capture mechanism” [IA-0005.03 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0005/03/) |
| **IA-0006** · Compromise Hosted Payload | 호스티드 탑재체와 호스트의 방향을 구별한다. IA-0013과의 관계는 1절의 선후 관계 보류 표에 있다. | “host spacecraft” [IA-0006 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0006/) |
| **IA-0007** · Compromise Ground System | 지상 구간에서 일어난 사건과 탑재 측 실현된 결과를 구분한다. | “ground segment” [IA-0007 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0007/) |
| **IA-0007.01** · Compromise On-Orbit Update | 갱신 절차에 대한 변경만으로 궤도상 설치까지 확정할 수 없다. | “produces and transmits updates” [IA-0007.01 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0007/01/) |
| **IA-0007.02** · Malicious Commanding via Valid GS | 명령의 외형·출처와 위성에서 수행된 결과를 구별한다. | “legitimate-looking commands” [IA-0007.02 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0007/02/) |
| **IA-0008** · Rogue External Entity | 인가된 지상 구조 바깥의 주체를 다룬다. | “authorized ground architecture” [IA-0008 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0008/) |
| **IA-0008.01** · Rogue Ground Station | 외부 지상 시스템이 송신했다는 사실과 위성 수락 여부를 구분한다. | “their own ground system” [IA-0008.01 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0008/01/) |
| **IA-0008.02** · Rogue Spacecraft | 외부 위성이 주체다. 상대 위성에 미친 결과는 따로 본다. | “their own satellite” [IA-0008.02 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0008/02/) |
| **IA-0008.03** · ASAT/Counterspace Weapon | 외부 플랫폼에 의한 영향과 실제 위성 상태 전환을 구별한다. | “outside authorized ground pathways” [IA-0008.03 · 1문단 3문장](https://sparta.aerospace.org/technique/IA-0008/03/) |
| **IA-0009** · Trusted Relationship | 기존 신뢰 관계가 주요 특징이다. | “mission already trusts” [IA-0009 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0009/) |
| **IA-0009.01** · Mission Collaborator (academia, international, etc.) | 협력기관과 임무 운영 주체 사이의 책임 경계가 중요하다. | “distributed teams” [IA-0009.01 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0009/01/) |
| **IA-0009.02** · Vendor | 공급자에 부여된 운영 역할을 다룬다. | “support mission systems” [IA-0009.02 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0009/02/) |
| **IA-0009.03** · User Segment | 사용자 구간과 임무 핵심 구간은 다른 자산 범위다. | “end users” [IA-0009.03 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0009/03/) |
| **IA-0010** · Unauthorized Access During Safe-Mode | Safe 상태는 이 사례의 시간적 배경이다. 이 기법이 Safe를 유발했다는 뜻은 아니다. | “coincide with safe-mode” [IA-0010 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0010/) |
| **IA-0011** · Auxiliary Device Compromise | 주변기기와 이동식 매체가 구분되는 사례다. | “peripherals and removable media” [IA-0011 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0011/) |
| **IA-0012** · Assembly, Test, and Launch Operation Compromise | 시험·통합 시점의 사건을 궤도상 영향과 구분한다. | “Assembly, Test, and Launch Operation” [IA-0012 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0012/) |
| **IA-0013** · Compromise Host Spacecraft | IA-0006과 반대 방향이라는 직접 인용이다. 시간 순서를 뜻하지 않는다. | “The inverse of” [IA-0013 · 1문단 1문장](https://sparta.aerospace.org/technique/IA-0013/) |

<a id="audit-ex"></a>

### EX · 실행 (60개)

| 기법 | Description에서 확인한 범위 | 식별 구절과 위치 |
| --- | --- | --- |
| **EX-0001** · Replay | 기존 트래픽의 재전달과 실제 기능 재실행을 구별한다. | “previously captured traffic” [EX-0001 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0001/) |
| **EX-0001.01** · Command Packets | 과거에 수락된 명령이 현재에도 수락됐다고 단정할 수 없다. | “previously accepted” [EX-0001.01 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0001/01/) |
| **EX-0001.02** · Bus Traffic Replay | 버스에서 과거 값이 재사용될 수 있다. 코드 변경은 필수가 아니다. | “stale sensor values” [EX-0001.02 · 1문단 3문장](https://sparta.aerospace.org/technique/EX-0001/02/) |
| **EX-0002** · Position, Navigation, and Timing (PNT) Geofencing | 위치·시간이 실행 조건인 사례다. 위치나 시각 자체를 조작했다는 뜻은 아니다. | “geometric and temporal criteria” [EX-0002 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0002/) |
| **EX-0003** · Modify Authentication Process | 인증 처리 변경의 대상이 설정인지 구현인지 구별해야 한다. | “validates authority” [EX-0003 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0003/) |
| **EX-0004** · Compromise Boot Memory | 부팅 이미지 교체 사례와 부팅 설정만 바뀐 사례는 Impact가 다르다. | “boot images” [EX-0004 · 1문단 3문장](https://sparta.aerospace.org/technique/EX-0004/) |
| **EX-0005** · Exploit Hardware/Firmware Corruption | 펌웨어·하드웨어 수준에서 일어나는 여러 형태의 상위 항목이다. | “software stack” [EX-0005 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0005/) |
| **EX-0005.01** · Design Flaws | 기존 설계 특성이 실제 기능 변경과 같은 의미는 아니다. | “hardware/logic design” [EX-0005.01 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0005/01/) |
| **EX-0005.02** · Malicious Use of Hardware Commands | 기존 장치 기능이 설계대로 동작하면서 오용되는 사례가 현행 IMP-0007에 대응한다. | “legitimate device capabilities” [EX-0005.02 · 1문단 5문장](https://sparta.aerospace.org/technique/EX-0005/02/) |
| **EX-0006** · Disable/Bypass Encryption | 보호 기능의 적용 방식 변화와 데이터 내용의 변화를 분리한다. | “confidentiality or integrity” [EX-0006 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0006/) |
| **EX-0007** · Trigger Single Event Upset | 일시적인 이상과 지속적인 구현 변경은 별도로 확인한다. | “transient bit flip” [EX-0007 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0007/) |
| **EX-0008** · Time Synchronized Execution | 시계를 실행에 사용하는 사실만으로 시계가 변조됐다고 판정하지 않는다. | “onboard clocks” [EX-0008 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0008/) |
| **EX-0008.01** · Absolute Time Sequences | 절대시각을 실행 조건으로 쓰는 경우다. | “fixed wall-clock timestamp” [EX-0008.01 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0008/01/) |
| **EX-0008.02** · Relative Time Sequences | 기준 사건 후 경과시간을 쓰는 경우다. | “elapsed time” [EX-0008.02 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0008/02/) |
| **EX-0009** · Exploit Code Flaws | 기존 코드 결함에 의한 실행과 코드 교체는 다른 사건이다. | “existing code paths” [EX-0009 · 1문단 3문장](https://sparta.aerospace.org/technique/EX-0009/) |
| **EX-0009.01** · Flight Software | 비행 SW에서 처리 이상과 지속 설정 변경 등의 결과가 갈릴 수 있다. | “Flight software” [EX-0009.01 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0009/01/) |
| **EX-0009.02** · Operating System | 운영체제 범위의 행위가 대상이다. 운영체제 계열 자체는 Impact가 아니다. | “OS layer” [EX-0009.02 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0009/02/) |
| **EX-0009.03** · Known Vulnerability (COTS/FOSS) | 기존 구성품의 알려진 결함과 실제 임무 결과를 구별한다. | “software composition” [EX-0009.03 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0009/03/) |
| **EX-0010** · Malicious Code | 실행 가능한 로직이 도입된다. 활성화와 결과는 시점이 다를 수 있다. | “executable logic” [EX-0010 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0010/) |
| **EX-0010.01** · Ransomware | 데이터 접근 불능과 설정을 쓸 수 없는 상황을 구분한다. | “data or critical configuration” [EX-0010.01 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0010/01/) |
| **EX-0010.02** · Wiper Malware | 정보가 소실된 경우와 실행 이미지까지 손상된 경우를 구분한다. | “irreversible loss” [EX-0010.02 · 1문단 5문장](https://sparta.aerospace.org/technique/EX-0010/02/) |
| **EX-0010.03** · Rootkit | 관측 기록에 보이는 내용과 실제 시스템 상태가 달라질 수 있다. | “hides the presence” [EX-0010.03 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0010/03/) |
| **EX-0010.04** · Bootkit | 운영체제 시작 전 구현을 다룬다. 개별 설정 변경과 구분한다. | “pre-OS boot chain” [EX-0010.04 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0010/04/) |
| **EX-0010.05** · On-Board Process Injection | 이미 실행 중인 프로세스에서의 변화다. 지속 설치가 필수는 아니다. | “trusted onboard software processes” [EX-0010.05 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0010/05/) |
| **EX-0011** · Exploit Reduced Protections During Safe-Mode | 이미 Safe인 기간을 이용하는 사례다. 모드 전환의 원인으로 기록하지 않는다. | “vehicle is in safe-mode” [EX-0011 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0011/) |
| **EX-0012** · Modify On-Board Values | 변경한 대상이 설정인지 측정 데이터인지 먼저 구분한다. | “live or persistent data” [EX-0012 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0012/) |
| **EX-0012.01** · Registers | 레지스터의 역할에 따라 실제 운용 결과가 달라진다. | “internal registers” [EX-0012.01 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0012/01/) |
| **EX-0012.02** · Internal Routing Tables | 라우팅 표 변경은 설정 변경으로, 뒤따른 오배송은 흐름 변경으로 분류할 수 있다. | “lookup tables” [EX-0012.02 · 1문단 5문장](https://sparta.aerospace.org/technique/EX-0012/02/) |
| **EX-0012.03** · Memory Write/Loads | 메모리에 적재된 대상이 데이터인지 실행 코드인지 구분한다. | “load services” [EX-0012.03 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0012/03/) |
| **EX-0012.04** · App/Subscriber Tables | 구독 설정과 수신 누락은 서로 다른 확인 대상이다. | “subscriber (or application) tables” [EX-0012.04 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0012/04/) |
| **EX-0012.05** · Scheduling Algorithm | 스케줄 설정 변화가 정상 작업의 자원 경합으로 이어지는 사례가 있다. | “real-time scheduling” [EX-0012.05 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0012/05/) |
| **EX-0012.06** · Science/Payload Data | 과학 데이터와 그 의미를 결정하는 메타데이터의 변경을 함께 다룬다. | “Payload data” [EX-0012.06 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0012/06/) |
| **EX-0012.07** · Propulsion Subsystem | 추진계 설정·측정값 변화와 실제 소모량을 구분한다. | “sensed values” [EX-0012.07 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0012/07/) |
| **EX-0012.08** · Attitude Determination & Control Subsystem | 자세제어 추정·제어 변화와 실제 모드 전환을 구분한다. | “estimation or control” [EX-0012.08 · 1문단 2문장](https://sparta.aerospace.org/technique/EX-0012/08/) |
| **EX-0012.09** · Electrical Power Subsystem | 전력 설정, 보고값, 실제 소모는 서로 다른 분류 대상이다. | “finite power” [EX-0012.09 · 1문단 5문장](https://sparta.aerospace.org/technique/EX-0012/09/) |
| **EX-0012.10** · Command & Data Handling Subsystem | 명령·텔레메트리 처리 설정과 실제 전달 결과를 나누어 본다. | “authoritative configuration” [EX-0012.10 · 1문단 4문장](https://sparta.aerospace.org/technique/EX-0012/10/) |
| **EX-0012.11** · Watchdog Timer (WDT) | 감시 타이머 설정 변화와 실제 재시작은 다른 사실이다. | “Watchdogs supervise liveness” [EX-0012.11 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0012/11/) |
| **EX-0012.12** · System Clock | 시각 기준 자체의 변화와 파생 데이터 손상을 구별한다. | “multiple time bases” [EX-0012.12 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0012/12/) |
| **EX-0012.13** · Poison AI/ML Training Data | 일반 학습 데이터 사례다. 보안 감시 모델 사례와 겹칠 수 있다. | “training corpus” [EX-0012.13 · 1문단 2문장](https://sparta.aerospace.org/technique/EX-0012/13/) |
| **EX-0013** · Flooding | 통신·처리 과부하의 직접·2차 결과와 재밍의 선행 여부를 따로 판정한다. [결과·반례](#flood-spoof-review) | “protective modes” [EX-0013 · 1문단 3문장](https://sparta.aerospace.org/technique/EX-0013/) |
| **EX-0013.01** · Valid Commands | 정상 형식 명령을 처리하느라 자원을 소비하는 경우다. | “legitimate telecommands” [EX-0013.01 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0013/01/) |
| **EX-0013.02** · Erroneous Input | 잘못된 입력의 처리 비용과 정상 메시지 순서 변화를 따로 기록할 수 있다. | “reorder legitimate messages” [EX-0013.02 · 1문단 3문장](https://sparta.aerospace.org/technique/EX-0013/02/) |
| **EX-0014** · Spoofing | 신뢰된 입력이 위조되는 경우다. 사전 도청의 필요성은 하위 5개 사례와 따로 대조했다. [하위 기법 검토](#flood-spoof-review) | “forges inputs” [EX-0014 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0014/) |
| **EX-0014.01** · Time Spoof | 소비 기능이 사용하는 기준 시각이 달라지는 사례다. | “time seen by onboard consumers” [EX-0014.01 · 1문단 2문장](https://sparta.aerospace.org/technique/EX-0014/01/) |
| **EX-0014.02** · Bus Traffic Spoofing | 버스상의 출처·전달 변화와 수신 정보의 진실성을 구분한다. | “internal command/data paths” [EX-0014.02 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0014/02/) |
| **EX-0014.03** · Sensor Data | 센서 측정값 이상과 실제 제어 상태 변화는 독립적으로 확인한다. | “fabricated or biased measurements” [EX-0014.03 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0014/03/) |
| **EX-0014.04** · Position, Navigation, and Timing (PNT) Spoofing | 항법 해와 시간 기준 중 실제로 영향을 받은 항목을 구별한다. | “navigation solution” [EX-0014.04 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0014/04/) |
| **EX-0014.05** · Ballistic Missile Spoof | 추적 결과의 오인과 관측 주체의 자원 사용을 구분한다. | “false targets” [EX-0014.05 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0014/05/) |
| **EX-0015** · Side-Channel Attack | 수동 관찰과 이상을 유발하는 경우를 같은 결과로 처리하지 않는다. | “physical byproducts of computation” [EX-0015 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0015/) |
| **EX-0016** · Jamming | 신호 간섭 자체와 지속될 수 있는 후속 영향을 구별한다. | “completely reversible” [EX-0016 · 1문단 3문장](https://sparta.aerospace.org/technique/EX-0016/) |
| **EX-0016.01** · Uplink Jamming | 업링크 명령 미수신은 기체의 시간 기준 변경과 별개다. | “acceptance of telecommands” [EX-0016.01 · 1문단 2문장](https://sparta.aerospace.org/technique/EX-0016/01/) |
| **EX-0016.02** · Downlink Jamming | 다운링크 수신자 측 영향과 위성 송신기 상태를 구분한다. | “users of a satellite” [EX-0016.02 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0016/02/) |
| **EX-0016.03** · Position, Navigation, and Timing (PNT) Jamming | 항법·시각 서비스 상실과 이를 의존하는 기능의 영향을 나누어 본다. | “Loss of PNT” [EX-0016.03 · 1문단 2문장](https://sparta.aerospace.org/technique/EX-0016/03/) |
| **EX-0017** · Kinetic Physical Attack | 물리적 손상이 중심이다. 이를 현행 디지털 메커니즘 하나로 일괄 분류할 수 없다. | “structural breakup” [EX-0017 · 1문단 3문장](https://sparta.aerospace.org/technique/EX-0017/) |
| **EX-0017.01** · Direct Ascent ASAT | 물리적 피해의 결과를 다룬다. 실제 손상이 확인된 범위를 기록한다. | “orbital debris” [EX-0017.01 · 1문단 5문장](https://sparta.aerospace.org/technique/EX-0017/01/) |
| **EX-0017.02** · Co-Orbital ASAT | 기계적 기능 이상이 중심인 경우다. | “mechanical disruption” [EX-0017.02 · 1문단 5문장](https://sparta.aerospace.org/technique/EX-0017/02/) |
| **EX-0018** · Non-Kinetic Physical Attack | 비접촉 물리적 영향의 상위 항목이다. 실제 지속 여부를 별도로 본다. | “physical effects” [EX-0018 · 1문단 1문장](https://sparta.aerospace.org/technique/EX-0018/) |
| **EX-0018.01** · Electromagnetic Pulse (EMP) | 전자계통 이상과 실제 장치 손상의 범위를 구별한다. | “single-event effects” [EX-0018.01 · 1문단 3문장](https://sparta.aerospace.org/technique/EX-0018/01/) |
| **EX-0018.02** · High-Powered Laser | 일시적 감지 상실과 영구 손상을 구분한다. | “temporary loss” [EX-0018.02 · 1문단 4문장](https://sparta.aerospace.org/technique/EX-0018/02/) |
| **EX-0018.03** · High-Powered Microwave | 회복 가능한 영향과 영구 영향을 구별한다. | “reversible or irreversible” [EX-0018.03 · 1문단 5문장](https://sparta.aerospace.org/technique/EX-0018/03/) |

<a id="audit-per"></a>

### PER · 지속성 (7개)

| 기법 | Description에서 확인한 범위 | 식별 구절과 위치 |
| --- | --- | --- |
| **PER-0001** · Memory Compromise | 재시작 후에도 남는 상태가 대상이다. 단순 일시 변화와 구분한다. | “survive resets” [PER-0001 · 1문단 1문장](https://sparta.aerospace.org/technique/PER-0001/) |
| **PER-0002** · Backdoor | 잠재 접근 경로와 그 경로의 실제 사용을 나눠 본다. | “covert access path” [PER-0002 · 1문단 1문장](https://sparta.aerospace.org/technique/PER-0002/) |
| **PER-0002.01** · Hardware Backdoor | 하드웨어에 존재하는 특성이 중심이다. | “physical design” [PER-0002.01 · 1문단 1문장](https://sparta.aerospace.org/technique/PER-0002/01/) |
| **PER-0002.02** · Software Backdoor | 소프트웨어 구현에 포함된 기능과 그 활성화를 구분한다. | “code paths” [PER-0002.02 · 1문단 1문장](https://sparta.aerospace.org/technique/PER-0002/02/) |
| **PER-0003** · Ground System Presence | 지상 시스템에서의 지속성이 곧 탑재체 변경을 뜻하지 않는다. | “mission ground infrastructure” [PER-0003 · 1문단 1문장](https://sparta.aerospace.org/technique/PER-0003/) |
| **PER-0004** · Replace Cryptographic Keys | 바뀐 키·정책과 그 뒤 정상 운영자의 수락 여부를 구분한다. | “across resets” [PER-0004 · 1문단 5문장](https://sparta.aerospace.org/technique/PER-0004/) |
| **PER-0005** · Credentialed Persistence | 유효 자격을 이용한 접근 유지 자체와 위성 기능의 변화는 별개다. | “valid credentials” [PER-0005 · 1문단 1문장](https://sparta.aerospace.org/technique/PER-0005/) |

<a id="audit-de"></a>

### DE · 방어 회피 (33개)

| 기법 | Description에서 확인한 범위 | 식별 구절과 위치 |
| --- | --- | --- |
| **DE-0001** · Disable Fault Management | 고장 감시·대응 기능이 영향을 받는다. 구현 변경과 설정 변경이 모두 가능하다. | “fault detection, isolation, and recovery” [DE-0001 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0001/) |
| **DE-0002** · Disrupt or Deceive Downlink | 텔레메트리 생성·전송·지상 표시 가운데 어느 단계가 영향을 받았는지 구분한다. | “telemetry chain” [DE-0002 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0002/) |
| **DE-0002.01** · Inhibit Ground System Functionality | 지상 표시의 정상 외관이 실제 정상 동작을 입증하지 않는다. | “appearance of nominal operation” [DE-0002.01 · 1문단 3문장](https://sparta.aerospace.org/technique/DE-0002/01/) |
| **DE-0002.02** · Jam Link Signal | 다운링크 이용 불가가 일어난 범위·기간을 확인한다. | “downlink signal” [DE-0002.02 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0002/02/) |
| **DE-0002.03** · Inhibit Spacecraft Functionality | 탑재 측에서 보고를 줄인 경우다. 지상 수신 장애와 구별한다. | “suppressed at the source” [DE-0002.03 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0002/03/) |
| **DE-0003** · On-Board Values Obfuscation | 운용값 은폐의 상위 항목이다. 실제값과 보고값이 다를 수 있다. | “housekeeping and control values” [DE-0003 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0003/) |
| **DE-0003.01** · Vehicle Command Counter (VCC) | 수락 카운터와 지상에 보고된 값을 따로 본다. | “telemetry field” [DE-0003.01 · 1문단 3문장](https://sparta.aerospace.org/technique/DE-0003/01/) |
| **DE-0003.02** · Rejected Command Counter | 거부 카운터·사유 기록의 변화와 실제 거부 건수를 구분한다. | “reason codes” [DE-0003.02 · 1문단 3문장](https://sparta.aerospace.org/technique/DE-0003/02/) |
| **DE-0003.03** · Command Receiver On/Off Mode | 수신기 활성 상태와 관제에서 인지한 연결 상태는 다르다. | “receiver enable states” [DE-0003.03 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0003/03/) |
| **DE-0003.04** · Command Receivers Received Signal Strength | 대상은 수신 신호 관련 설정이다. 통신 손실 자체와 구별한다. | “received signal parameters” [DE-0003.04 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0003/04/) |
| **DE-0003.05** · Command Receiver Lock Modes | 수신 동기 상태와 그 상태를 보고하는 지표를 구분한다. | “acquisition states” [DE-0003.05 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0003/05/) |
| **DE-0003.06** · Telemetry Downlink Modes | 표시량 감소와 데이터가 실제로 다른 경로를 택한 경우를 구분한다. | “virtual channels” [DE-0003.06 · 1문단 3문장](https://sparta.aerospace.org/technique/DE-0003/06/) |
| **DE-0003.07** · Cryptographic Modes | 실제 암호 설정과 그 설정을 나타내는 보고값을 별도로 본다. | “Mode indicators” [DE-0003.07 · 1문단 3문장](https://sparta.aerospace.org/technique/DE-0003/07/) |
| **DE-0003.08** · Received Commands | 저장된 명령 이력을 직접 수정하는 사례가 있다. | “command history” [DE-0003.08 · 1문단 4문장](https://sparta.aerospace.org/technique/DE-0003/08/) |
| **DE-0003.09** · System Clock for Evasion | 이력 표시만 바뀐 경우와 달리 기체 기준 시각 자체가 달라진다. | “authoritative time” [DE-0003.09 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0003/09/) |
| **DE-0003.10** · GPS Ephemeris | 궤도력 이상 징후와 실제 위치·궤도 변화는 별개다. | “ephemeris data” [DE-0003.10 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0003/10/) |
| **DE-0003.11** · Watchdog Timer (WDT) for Evasion | 감시 설정의 변화와 재시작 때 남은 증거를 구별한다. | “watchdog parameters” [DE-0003.11 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0003/11/) |
| **DE-0003.12** · Poison AI/ML Training for Evasion | 보안 감시 모델 학습 데이터가 대상이다. 일반 학습 데이터 변경과 중복될 수 있다. | “security monitoring” [DE-0003.12 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0003/12/) |
| **DE-0003.13** · Trusted Process Reporting Suppression | 보고 절차가 영향을 받는다. 보고 누락만으로 실제 장치 상태를 판정하지 않는다. | “operational reporting” [DE-0003.13 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0003/13/) |
| **DE-0004** · Masquerading | 인가된 것으로 보이는 출처와 실제 출처를 구분한다. | “authorized origin” [DE-0004 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0004/) |
| **DE-0005** · Subvert Protections via Safe-Mode | 이미 Safe인 때와 의도적으로 그 상태를 유발한 때를 구분한다. | “deliberately inducing it” [DE-0005 · 1문단 3문장](https://sparta.aerospace.org/technique/DE-0005/) |
| **DE-0006** · Modify Whitelist | 실행 허용 정책의 변경이다. 목록 변경만으로 추가 SW 실행을 확정할 수 없다. | “target whitelists” [DE-0006 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0006/) |
| **DE-0007** · Evasion via Rootkit | 실행 중 보고와 관측 내용을 숨기는 과정이 주제다. | “runtime concealment” [DE-0007 · 1문단 4문장](https://sparta.aerospace.org/technique/DE-0007/) |
| **DE-0008** · Evasion via Bootkit | 초기 부팅에서 관측 체계에 미치는 영향을 다룬다. | “running first” [DE-0008 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0008/) |
| **DE-0009** · Camouflage, Concealment, and Decoys (CCD) | 관측·인식에 미친 결과와 물리적 변화는 별개다. | “perception management” [DE-0009 · 1문단 4문장](https://sparta.aerospace.org/technique/DE-0009/) |
| **DE-0009.01** · Debris Field | 주변 물체와의 관측상 혼동을 다룬다. | “background debris” [DE-0009.01 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0009/01/) |
| **DE-0009.02** · Space Weather | 우주 환경이 이상 원인의 해석에 미치는 영향을 구분한다. | “space weather” [DE-0009.02 · 1문단 3문장](https://sparta.aerospace.org/technique/DE-0009/02/) |
| **DE-0009.03** · Trigger Premature Intercept | 관측·대응 주체가 소모한 자원과 우주선 자체 자원을 구별한다. | “resource exhaustion” [DE-0009.03 · 1문단 4문장](https://sparta.aerospace.org/technique/DE-0009/03/) |
| **DE-0009.04** · Targeted Deception of Onboard SSA/SDA Sensors | 기체 자체의 근접 센서·융합 결과가 대상이다. | “local sensors” [DE-0009.04 · 1문단 3문장](https://sparta.aerospace.org/technique/DE-0009/04/) |
| **DE-0009.05** · Corruption or Overload of Ground-Based SDA Systems | 지상 측 우주상황인식 결과와 탑재 상태를 구분한다. | “external decision-support picture” [DE-0009.05 · 1문단 4문장](https://sparta.aerospace.org/technique/DE-0009/05/) |
| **DE-0010** · Overflow Audit Log | 로그 공간 소진과 이미 저장된 이벤트 소실은 구별 가능한 두 사실이다. | “events are overwritten” [DE-0010 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0010/) |
| **DE-0011** · Credentialed Evasion | 자격이 유효해 보이는 것과 행위가 승인된 것은 별개다. | “valid credentials” [DE-0011 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0011/) |
| **DE-0012** · Component Collusion | 여러 구성요소의 행위가 결합되는 사례다. 단일 요소 관찰의 한계를 보여 준다. | “two or more” [DE-0012 · 1문단 1문장](https://sparta.aerospace.org/technique/DE-0012/) |

<a id="audit-lm"></a>

### LM · 측면 이동 (8개)

| 기법 | Description에서 확인한 범위 | 식별 구절과 위치 |
| --- | --- | --- |
| **LM-0001** · Hosted Payload | 호스트·탑재체 사이의 논리적 경계가 대상이다. | “host–payload boundary” [LM-0001 · 1문단 1문장](https://sparta.aerospace.org/technique/LM-0001/) |
| **LM-0002** · Exploit Lack of Bus Segregation | 버스 공유는 설계 관계다. 메시지 전달 변경이나 장치의 실제 동작은 따로 확인한다. | “share a common bus” [LM-0002 · 1문단 1문장](https://sparta.aerospace.org/technique/LM-0002/) |
| **LM-0003** · Constellation Hopping via Crosslink | 위성 간 이동에서 어느 위성에 어떤 관측 결과가 있는지 구별한다. | “inter-satellite links” [LM-0003 · 1문단 1문장](https://sparta.aerospace.org/technique/LM-0003/) |
| **LM-0004** · Visiting Vehicle Interface(s) | 방문 비행체와 실제 접속한 시점이 중요하다. | “attach events” [LM-0004 · 1문단 1문장](https://sparta.aerospace.org/technique/LM-0004/) |
| **LM-0005** · Virtualization Escape | 실행 영역 경계와 그 경계를 넘은 사실을 다룬다. | “across partitions” [LM-0005 · 1문단 1문장](https://sparta.aerospace.org/technique/LM-0005/) |
| **LM-0006** · Launch Vehicle Interface | 발사체와 탑재체의 일시적 인터페이스 관계가 대상이다. | “integration and ascent” [LM-0006 · 1문단 1문장](https://sparta.aerospace.org/technique/LM-0006/) |
| **LM-0006.01** · Rideshare Payload | 공동 발사 구성에서의 관계와 분리 후 비행을 구분한다. | “shared launches” [LM-0006.01 · 1문단 1문장](https://sparta.aerospace.org/technique/LM-0006/01/) |
| **LM-0007** · Credentialed Traversal | 자격으로 신뢰 경계를 넘는 사건이다. 같은 경계 안 재사용과 구별한다. | “legitimate credentials” [LM-0007 · 1문단 1문장](https://sparta.aerospace.org/technique/LM-0007/) |

<a id="audit-exf"></a>

### EXF · 정보 유출 (19개)

| 기법 | Description에서 확인한 범위 | 식별 구절과 위치 |
| --- | --- | --- |
| **EXF-0001** · Replay | 자료 재송신을 유도하는 경우다. 원본 데이터 내용 변경은 필수가 아니다. | “recorder playbacks” [EXF-0001 · 1문단 2문장](https://sparta.aerospace.org/technique/EXF-0001/) |
| **EXF-0002** · Side-Channel Exfiltration | 부수적 신호로 정보를 추론하는 경우를 다룬다. | “traffic patterns” [EXF-0002 · 1문단 1문장](https://sparta.aerospace.org/technique/EXF-0002/) |
| **EXF-0002.01** · Power Analysis Attacks | 전력 소비 패턴의 관측과 자원 고갈을 구분한다. | “power consumption” [EXF-0002.01 · 1문단 1문장](https://sparta.aerospace.org/technique/EXF-0002/01/) |
| **EXF-0002.02** · Electromagnetic Leakage Attacks | 전자기 방출로 정보를 얻는 행위다. 수동 관측만으로 구현 변경을 확정하지 않는다. | “radiates EM energy” [EXF-0002.02 · 1문단 1문장](https://sparta.aerospace.org/technique/EXF-0002/02/) |
| **EXF-0002.03** · Traffic Analysis Attacks | 트래픽 관찰 자료의 분석이다. 전달을 바꿨다는 뜻은 아니다. | “traffic flow” [EXF-0002.03 · 1문단 1문장](https://sparta.aerospace.org/technique/EXF-0002/03/) |
| **EXF-0002.04** · Timing Attacks | 시간차 측정과 시스템 기준 시각의 변경을 구분한다. | “Execution time” [EXF-0002.04 · 1문단 1문장](https://sparta.aerospace.org/technique/EXF-0002/04/) |
| **EXF-0002.05** · Thermal Imaging attacks | 열 관측에서의 정보 노출과 열제어 변경은 별개다. | “temperature profiling” [EXF-0002.05 · 1문단 2문장](https://sparta.aerospace.org/technique/EXF-0002/05/) |
| **EXF-0003** · Signal Interception | 전송 중인 정보의 수집이다. 수동 수집만으로 전달 경로 변화가 생기지 않는다. | “in transit” [EXF-0003 · 1문단 1문장](https://sparta.aerospace.org/technique/EXF-0003/) |
| **EXF-0003.01** · Uplink Exfiltration | 지상에서 위성으로 향하는 명령 트래픽 수집이다. | “ground to space” [EXF-0003.01 · 1문단 1문장](https://sparta.aerospace.org/technique/EXF-0003/01/) |
| **EXF-0003.02** · Downlink Exfiltration | 위성에서 지상으로 향하는 자료의 수집이다. | “spacecraft-to-ground traffic” [EXF-0003.02 · 1문단 1문장](https://sparta.aerospace.org/technique/EXF-0003/02/) |
| **EXF-0004** · Out-of-Band Communications Link | 대역 외 통신 경로 사용과 주 링크의 상태 변화를 구별한다. | “secondary links” [EXF-0004 · 1문단 1문장](https://sparta.aerospace.org/technique/EXF-0004/) |
| **EXF-0005** · Proximity Operations | 근접 플랫폼이 수집 주체다. 대상 차량에 논리적 변경이 필수는 아니다. | “collection platform” [EXF-0005 · 1문단 1문장](https://sparta.aerospace.org/technique/EXF-0005/) |
| **EXF-0006** · Modify Communications Configuration | 통신 설정 변경과 실제 전달 대상 변경을 구분한다. | “link configuration” [EXF-0006 · 1문단 1문장](https://sparta.aerospace.org/technique/EXF-0006/) |
| **EXF-0006.01** · Software Defined Radio | 무선 SW 갱신과 통신 프로파일 변경이 서로 다른 경우로 나온다. | “configuration profiles” [EXF-0006.01 · 1문단 3문장](https://sparta.aerospace.org/technique/EXF-0006/01/) |
| **EXF-0006.02** · Transponder | 중계 설정 변경과 뒤따른 정보 전달을 따로 본다. | “regenerative transponders” [EXF-0006.02 · 1문단 1문장](https://sparta.aerospace.org/technique/EXF-0006/02/) |
| **EXF-0007** · Compromised Ground System | 지상에서 자료가 노출될 수 있다. 탑재 시스템의 수정은 필수가 아니다. | “ground infrastructure” [EXF-0007 · 1문단 1문장](https://sparta.aerospace.org/technique/EXF-0007/) |
| **EXF-0008** · Compromised Developer Site | 개발 환경에서의 자료 유출은 비행 전에도 일어날 수 있다. | “development or integration environments” [EXF-0008 · 1문단 1문장](https://sparta.aerospace.org/technique/EXF-0008/) |
| **EXF-0009** · Compromised Partner Site | 파트너 환경의 정보 노출과 위성 자체 상태를 구분한다. | “third-party infrastructure” [EXF-0009 · 1문단 1문장](https://sparta.aerospace.org/technique/EXF-0009/) |
| **EXF-0010** · Payload Communication Channel | 주 관제 링크와 구분되는 탑재체 채널의 데이터 전달을 다룬다. | “separate from the primary” [EXF-0010 · 1문단 1문장](https://sparta.aerospace.org/technique/EXF-0010/) |
