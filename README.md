# SatVAL

## 1. SatVAL 소개

SatVAL은 위성·지상 시스템의 **데이터 흐름도(DFD)**, 운용 시나리오, 공격자 초기 자원을 입력해 공격 경로를 살펴보는 로컬 웹 도구입니다. 입력으로 `static.P`를 만들고 SPARTA 기반 MulVAL 규칙으로 선택한 목표까지의 공격 그래프를 계산합니다. 여러 위성과 지상국을 한 프로젝트에 배치할 수 있습니다.

**사용 순서:** System DFD에서 시스템·목표와 Contact calculation ON/OFF 지정 → Scenario에서 ON일 때 시간·궤도·RF 조건 입력 → Attacker assumptions에서 초기 자원 지정 → Attack graph에서 계산·확인

아래는 도구에서 계산한 OPS-SAT 예시의 결과 화면입니다. 그래프의 결론은 **입력한 모델과 가정에서 도출된 경로**를 뜻합니다.

![OPS-SAT 예시의 공격 그래프 결과](assets/screenshots/05-attack-graph.png)

## 2. 설치 및 실행

Windows 기준으로 Python 3.10 이상, Node.js 22.12 이상, Docker Desktop이 필요합니다. PowerShell에서 다음 명령을 순서대로 실행합니다.

```powershell
git clone https://github.com/jje0n9/satval.git
cd satval
docker pull wilbercui/mulval
npm install -g pnpm@11
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-web.txt
cd web
pnpm install --frozen-lockfile
pnpm build
cd ..
.\.venv\Scripts\python.exe -m satval_web
```

브라우저에서 <http://127.0.0.1:8765>를 엽니다. 공격 그래프 계산 전에는 Docker Desktop이 실행 중이어야 합니다. 첫 설치를 마친 뒤에는 저장소 루트의 `start-editor.cmd`로 서버를 다시 시작할 수 있습니다.

> 💡 먼저 완성된 프로젝트를 살펴보고 싶다면 [4. 예시 프로젝트 (OPS-SAT)](#4-예시-프로젝트-ops-sat)로 이동하세요.

## 3. 새 프로젝트 만들기

### 3.1. 빈 프로젝트 생성

오른쪽 위 **Open → New blank project**를 선택합니다. 새 프로젝트의 DFD는 비어 있고 **Contact calculation은 ON**입니다. 처음에는 지상국과 위성 하나씩만 그려도 됩니다.

![새 프로젝트의 빈 DFD 화면](assets/screenshots/07-blank-project.png)

### 3.2. System DFD 그리기

1. 화면 위쪽 **+ Satellite**, **+ Ground station**으로 영역을 추가합니다. 영역 이름을 자신의 시스템에 맞게 바꿉니다.
2. 오른쪽 **Stencils**에서 구성요소를 끌어 영역 안에 놓거나 더블 클릭해 배치합니다. 처음 연습할 때는 지상국의 **Ground Segment Transmission and Reception Module Process**, 위성의 **Satellite communications module**과 **Command and Data Handling** 요소로 시작할 수 있습니다. 아래 연습 화면에서는 표시 이름을 각각 **Ground radio**, **SATCOM**, **C&DH**로 바꿨습니다.
3. 요소의 연결점에서 다른 요소로 화살표를 그립니다. 화살표를 클릭해 오른쪽 **Properties**에서 **Flow type**과 **Carried data**를 고릅니다. 연습 화면처럼 Ground radio → SATCOM은 *Uplink / command*, SATCOM → Ground radio는 *Downlink / telemetry*, SATCOM → C&DH는 위성 내부 *command* 흐름으로 둡니다.
4. 지상 송수신기 요소의 **[위성 이름] Mission role**에서 해당 위성과의 임무 관계를 선택합니다. ON에서 지상국·위성 링크를 판정할 때 필요한 설정입니다.
5. 위성 영역의 시작 모드를 확인합니다. 새 위성은 **Operational**로 시작하며, 모델에 맞으면 **Pre-launch** 또는 **Safe**로 바꿉니다.
6. 아래 **Confirm DFD and select scope**에서 **Attack entry element**(공격자가 처음 접근하려는 요소), **Target element**(영향을 확인할 요소), **Final goal**(IMP 기법명)을 선택합니다. Entry 선택만으로 접근 권한이 생기지는 않습니다.

![연습용 위성·지상국 DFD와 요소 속성 패널](assets/screenshots/02-system-dfd.png)

**Contact calculation** 스위치는 DFD 화면 위쪽에 있습니다. **ON**은 시간·궤도·위치·RF 조건으로 위성 링크를 계산합니다. **OFF**는 그린 링크를 시나리오 가정으로 사용하며 실제 접촉을 검증하지 않습니다. 궤도나 RF 자료가 없으면 OFF로 논리적 공격 경로부터 살펴볼 수 있습니다. 근거 없는 궤도·RF 값을 임의로 채워 물리 검증 결과처럼 해석하지 마세요.

### 3.3. Scenario 입력하기

왼쪽 **Scenario**를 누르면 DFD에서 지정한 Entry, Target, Final goal이 **Scope from DFD**에 보입니다. 잘못 골랐다면 **Change in DFD**를 누릅니다.

**OFF일 때:** 시간·궤도·RF 입력란이 잠깁니다. DFD에 그린 임무 링크와 공격자 가정으로 그래프를 계산할 수 있습니다. 물리적 접촉이나 명령 수신 성공을 확인한 결과는 아닙니다.

**ON일 때:** 아래 세 화면을 차례로 확인합니다. 캡처의 숫자와 TLE는 **입력 위치를 보여주기 위한 가상 모델 값**이며 OPS-SAT 자료나 다른 위성에 복사할 값이 아닙니다.

**① 1 Time, location, and orbit:** 분석할 UTC 기간과 링크에 참여하는 위성·지상국의 위치 정보를 입력합니다.

![ON 시나리오의 분석 기간, TLE, 지상국 위치 입력](assets/screenshots/08-scenario-on-time-orbit.png)

<details>
<summary>시간·궤도·지상국 항목별 설명 펼치기</summary>

| 화면 항목 | 의미와 단위 | 언제 입력하나요? |
| --- | --- | --- |
| Start / End · UTC | 접촉을 검사할 시작·종료 시각. 종료가 시작보다 늦어야 합니다. | ON 분석에 필요합니다. 브라우저가 오전·오후로 표시해도 **UTC 시각**을 입력합니다. |
| Orbit sample interval (seconds) | 궤도·접촉을 몇 초 간격으로 확인할지 정합니다. | 새 프로젝트 기본값은 **60초**입니다. 먼저 그대로 사용하세요. 짧은 접촉을 더 자세히 보려면 줄일 수 있으나 계산량이 늘어납니다. |
| Satellite initial mode | 분석 시작 시 위성의 Pre-launch / Operational / Safe 상태입니다. | 위성별로 선택합니다. 새 위성은 Operational이 기본값입니다. |
| TLE Line 1 / Line 2 | 해당 위성의 궤도 정보를 담은 두 줄입니다. | ON에서 그 위성의 링크를 계산하려면 **두 줄 모두** 필요합니다. 도구가 TLE를 생성하지는 않습니다. |
| Latitude / Longitude (°) | 지상국 위치의 위도·경도입니다. 위도는 −90°부터 90°까지, 경도는 −180°부터 180°까지입니다. | ON에서 해당 지상국 링크를 계산할 때 두 값이 필요합니다. |
| Altitude (m) | 지상국의 해발고도입니다. | 선택 항목이며 빈칸은 **0 m**로 처리합니다. |
| Served satellite / Operation start·end | 지상국이 특정 위성을 운용하는 별도 시간 구간입니다. | 별도 구간이 있을 때만 고릅니다. 비워 두면 DFD의 Mission role과 전체 분석 기간을 사용합니다. 별도 구간을 입력한다면 대상 위성과 시작·종료를 함께 지정합니다. |

</details>

**② 2 Per-link communications:** DFD에 그린 상향링크·하향링크·교차링크만 나타납니다. 상향·하향링크의 이름을 펼쳐 연결된 송신기와 수신기의 RF 값을 입력합니다. 상향링크는 **지상국이 송신, 위성이 수신**하며 하향링크는 반대입니다. 교차링크에는 위성별 **Crosslink profile**과 **Common crosslink settings**가 표시됩니다.

![ON 시나리오의 상향링크 주파수와 송수신 조건](assets/screenshots/09-scenario-on-rf.png)

<details>
<summary>링크·RF 항목별 설명 펼치기</summary>

| 화면 항목 | 의미와 단위 | 접촉 판정에서의 용도 |
| --- | --- | --- |
| Center frequency (Hz) | 해당 링크의 중심 주파수입니다. 예: 2.05 GHz는 **2050000000 Hz**입니다. | RF 링크 계산에 필요합니다. 이 입력을 바꾸면 연결된 양쪽 자산에 같은 주파수가 설정됩니다. |
| Transmit power (W) | 송신 전력입니다. | 송신기 쪽에 양수 값이 필요합니다. |
| Transmitter / receiver antenna gain (dBi) | 각 안테나의 이득입니다. | 양쪽 값을 입력합니다. |
| Receiver bandwidth (Hz) | 수신기가 처리하는 대역폭입니다. | 수신기 쪽에 양수 값이 필요합니다. |
| Noise figure (dB) / Required SNR (dB) | 수신기 잡음 특성과 신호 판정 기준입니다. | 수신기 쪽에 입력합니다. |
| Transmitter bandwidth (Hz) | 송신 신호의 대역폭입니다. | 해당 장비 자료가 있으면 입력합니다. 현재 화면의 기본 RF 준비 상태 판정에서는 수신 대역폭이 필요합니다. |
| Modulation / Waveform | 양쪽 장비의 변조·파형 호환성 정보입니다. | **선택 항목**입니다. 양쪽을 비워 두면 호환성을 확인하지 않고 설계상 맞는 것으로 가정합니다. |
| Common crosslink settings | 위성 간 링크의 최대 거리(km), 지구 차폐 확인 등입니다. | DFD에 교차링크를 그렸을 때만 나타납니다. 최대 거리 빈칸은 계산기의 기본값 **5000 km**, 지구 차폐 확인은 기본 사용으로 처리됩니다. |
| Optical medium | DFD에서 광학 링크로 지정한 흐름입니다. | 현재 광학 지향 계산을 지원하지 않아 ON 접촉 검증에서 제외됩니다. |

</details>

**③ 3 Review inputs:** 입력 상태를 점검합니다. **Analysis period**, 위성 **orbit**, 지상국 **location**, 링크별 **Mission role**과 **RF**가 준비되었는지 확인하세요. Mission role이 비어 있으면 **System DFD**의 지상국 송수신기 속성으로 돌아갑니다.

![ON 시나리오의 입력 검토 화면](assets/screenshots/10-scenario-on-review.png)

**Calculation inputs ready는 “값이 준비됨”을 뜻하며 “접촉이 실제로 발생함”을 뜻하지 않습니다.** 이 화면의 **Contact calculation**으로 계산 결과를 확인하거나, **Attack graph → Calculate graph**에서 전체 분석을 실행합니다. 값이 일부 비어 있어도 화면 이동은 가능하지만 해당 위성 링크가 검증·도출되지 않을 수 있습니다. ON은 **임무의 위성 링크**를 계산하며 공격자 장비의 실제 RF 접촉까지 자동 계산하지는 않습니다.

### 3.4. Attacker assumptions 입력하기

왼쪽 **Attacker assumptions**에서 시나리오 시작 시점에 공격자가 이미 가진 자원은 **Initially held or controlled**, 나중에 획득할 가능성을 모델링할 자원은 **Available to acquire**에 둡니다. **Type of resource to add → Add**로 자원을 추가한 뒤 오른쪽에서 적용 대상을 지정합니다.

![공격자 초기 자원과 적용 대상 선택](assets/screenshots/04-attacker-assumptions.png)

자격증명은 **Target service**와 **Credential scope**(예: login, read, write)를, RF 장비는 **Target data flow**와 장비 대역을 확인합니다. 도구가 선택한 자원이 모든 요소에 자동으로 통한다고 가정하지 않습니다. **OFF**에서 RF 장비가 특정 흐름에 프레임을 보내거나 받을 수 있다고 두려면 그 장비의 **Frame-contact assumption**을 명시해야 합니다. 이는 분석 가정이지 계산된 접촉이 아닙니다.

### 3.5. 분석 결과 확인하기

왼쪽 **Attack graph → Calculate graph**를 누릅니다. **Logic graph**는 입력 사실·보조 규칙·SPARTA 기법이 목표에 이르는 관계를 보여줍니다. AND는 전제가 모두 필요하다는 뜻이고 OR는 대안 경로입니다. 노드를 선택하면 그 결론에 쓰인 전제를 확인할 수 있습니다.

**DFD path**에는 이번 증명에 사용된 요소와 흐름이 진한 선으로 표시됩니다. **Path priority**는 도출된 경로의 우선순위를 보여줍니다.

![공격 증명에 사용된 DFD 흐름](assets/screenshots/06-dfd-path.png)

**Download static.P**는 현재 모델에서 만들어진 규칙 엔진 입력을 내려받습니다. **Goal not reached**는 현재 모델·가정·규칙으로 선택한 목표가 도출되지 않았다는 뜻입니다. 실제 시스템의 안전성을 판정한 문구는 아닙니다.

### 3.6. 저장하고 다시 열기

오른쪽 위 **Save**는 프로젝트를 현재 브라우저에 저장합니다. **Export**는 편집 가능한 프로젝트 JSON을 내려받고, 다른 환경에서는 **Open → Open project JSON file**로 다시 엽니다. `static.P`는 계산용 생성 입력이므로 프로젝트를 보관하려면 JSON을 내보내세요.

## 4. 예시 프로젝트 (OPS-SAT)

### 4.1. 사례 소개와 모델 범위

이 저장소의 공개 예시는 [ESA가 소개한 OPS-SAT 궤도상 보안 시연](https://www.esa.int/Enabling_Support/Operations/ESA_oversees_in-orbit_cybersecurity_demonstration)과 [시연 발표 자료](https://9332937.fs1.hubspotusercontent-na1.net/hubfs/9332937/Hack%20CYSAT%20Thal%C3%A8s.pdf?_hsmi=258058261)를 토대로 만든 **논리적 DFD**입니다. 실제 장비 배선도나 모든 접촉 시각을 재현하지 않습니다. 공개 자료에 정확한 시각·지상국 위치가 없으므로 **Contact calculation OFF**입니다.

### 4.2. 예시 열기와 구성 확인

**Open → Example project → OPS-SAT security demonstration**을 선택합니다. 편집 가능한 원본은 [`examples/projects/c3-opsat-evidence.satval-v2.json`](examples/projects/c3-opsat-evidence.satval-v2.json)입니다.

![Open 메뉴에서 OPS-SAT 예시 선택](assets/screenshots/01-open-example.png)

**System DFD**에서 지상 실험 소프트웨어, OPS-SAT의 탑재 실험·처리 요소, 이들 사이의 데이터 흐름을 볼 수 있습니다. **Scenario**에는 Entry가 **ground application**, Target이 **OPS-SAT**, 최종 목표가 **IMP-0010 Data manipulation**으로 선택되어 있습니다. **Attacker assumptions**에는 실험 페이로드 접근 자격과 준비된 exploit 도구가 초기 자원으로 들어 있습니다.

### 4.3. 결과 해석

**Attack graph → Calculate graph**를 실행하면 위의 대표 결과 화면처럼 선택한 목표까지의 규칙 경로가 나타납니다. **DFD path**에서는 이 증명에 사용된 흐름을 확인할 수 있습니다. 이 예시의 링크는 OFF 모드의 **DFD 가정**이므로 그래프가 목표에 도달해도 특정 시각에 실제 RF 접촉이 있었다는 증거는 아닙니다.

<details>
<summary>자주 묻는 질문 펼치기</summary>

| 질문 | 답 |
| --- | --- |
| 위성 TLE나 RF 값이 없으면 시작할 수 없나요? | **Contact calculation OFF**로 DFD와 공격자 가정의 논리적 경로를 분석할 수 있습니다. 물리 접촉 검증 결과로 해석하지는 마세요. |
| ON의 Review inputs가 모두 준비되면 공격이 가능한가요? | 아닙니다. 준비 상태는 입력 완성 여부입니다. 계산된 접촉과 공격 그래프 결과를 따로 확인하세요. |
| Goal not reached는 무슨 뜻인가요? | 선택한 목표가 **현재 입력과 규칙에서** 도출되지 않았다는 뜻입니다. DFD 방향·전달 데이터, Entry·Target, 초기 자원, ON의 링크 계산 결과를 차례로 확인하세요. |
| Docker 관련 오류가 나면? | Docker Desktop이 실행 중인지, `wilbercui/mulval` 이미지가 설치되었는지 확인하세요. |
| Save와 Export의 차이는? | Save는 이 브라우저에 저장하고 Export는 다른 환경에서 열 수 있는 JSON 파일을 내려받습니다. |

</details>
