# SatVAL 사용 설명서

SatVAL은 위성·지상 시스템의 데이터 흐름도(DFD)를 그리고 공격 경로를 확인하는 로컬 웹 도구입니다. **System DFD → Scenario → Attacker assumptions → Attack graph** 순서로 입력하면 `static.P`를 생성하고 SPARTA 기반 MulVAL 규칙으로 선택한 목표까지의 경로를 계산합니다. 여러 위성과 지상국을 한 프로젝트에 배치할 수 있습니다.

이 설명서는 저장소에 포함된 **OPS-SAT 예시 하나**를 실제로 열어 결과를 확인하는 순서로 작성했습니다. 화면은 현재 웹 도구에서 캡처했습니다.

## 1. 설치하고 실행하기

Windows 기준으로 Python 3.10 이상, Node.js 22.12 이상, Docker Desktop이 필요합니다. PowerShell에서 다음 명령을 실행합니다.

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

브라우저에서 <http://127.0.0.1:8765>를 엽니다. 그래프 계산 전에 Docker Desktop이 실행 중이어야 합니다. 설치가 끝난 뒤에는 저장소 루트의 `start-editor.cmd`로 다시 시작할 수 있습니다.

## 2. OPS-SAT 예시 열기

오른쪽 위 **Open → Example project → OPS-SAT security demonstration**을 선택합니다.

![Open 메뉴에서 OPS-SAT 예시 선택](assets/screenshots/01-open-example.png)

예시는 [ESA가 소개한 궤도상 보안 시연](https://www.esa.int/Enabling_Support/Operations/ESA_oversees_in-orbit_cybersecurity_demonstration)과 [시연 발표 자료](https://9332937.fs1.hubspotusercontent-na1.net/hubfs/9332937/Hack%20CYSAT%20Thal%C3%A8s.pdf?_hsmi=258058261)를 바탕으로 만든 논리적 모델입니다. 실제 장비 배선도는 아닙니다. 편집 가능한 프로젝트 파일은 [`examples/projects/c3-opsat-evidence.satval-v2.json`](examples/projects/c3-opsat-evidence.satval-v2.json)입니다.

## 3. System DFD 확인하기

예시를 열면 지상 실험 소프트웨어와 OPS-SAT 영역, 그 안의 구성요소와 데이터 흐름이 보입니다. **요소나 화살표를 클릭**하면 오른쪽 **Properties**에서 이름·기능·전달 데이터 등 해당 항목의 속성을 확인하거나 바꿀 수 있습니다.

![OPS-SAT 예시의 System DFD와 Properties](assets/screenshots/02-system-dfd.png)

화면 위쪽의 **Contact calculation**은 위성 링크 판정 방식입니다.

- **ON:** 분석 시각, 궤도, 지상국 위치와 RF 조건으로 접촉을 계산합니다.
- **OFF:** DFD에 그린 위성 링크를 시나리오 가정으로 사용합니다. 실제 접촉을 확인했다는 의미는 아닙니다.

OPS-SAT 예시는 공개 자료에 정확한 접촉 시각과 지상국 위치가 없어 **OFF**입니다. 아래쪽 **Confirm DFD and select scope**에서 공격 시작 요소(Entry), 영향받는 요소(Target), 최종 IMP 목표를 지정할 수 있습니다. 예시에는 각각 **ground application**, **OPS-SAT**, **IMP-0010 Data manipulation**이 선택되어 있습니다. Entry 지정만으로 공격자에게 접근 권한이 생기지는 않습니다.

## 4. Scenario 확인하기

왼쪽 **Scenario**를 누릅니다. 화면 위쪽 **Scope from DFD**에 선택한 Entry, Target, 최종 목표가 표시됩니다.

![접촉 계산이 OFF인 OPS-SAT 시나리오](assets/screenshots/03-scenario.png)

이 예시는 OFF이므로 접촉 계산 입력이 잠겨 있습니다. 직접 만든 프로젝트에서 ON을 선택했다면 **1 Time, location, and orbit**에 UTC 분석 기간, 위성 TLE 두 줄, 지상국 위도·경도를 입력하고, **2 Per-link communications**에 필요한 상향·하향·교차링크의 송수신 조건을 입력합니다. **3 Review inputs**에서 빠진 값을 확인합니다. ON/OFF 전환은 **System DFD**의 스위치에서 합니다.

## 5. Attacker assumptions 확인하기

왼쪽 **Attacker assumptions**를 누릅니다. **Initially held or controlled**는 공격자가 시나리오 시작 시점에 이미 가진 장비·권한입니다. 항목을 선택하면 오른쪽에서 적용 대상과 범위를 확인할 수 있습니다.

![OPS-SAT 예시의 공격자 초기 자원과 적용 범위](assets/screenshots/04-attacker-assumptions.png)

예시에는 **실험 페이로드 접근 자격**과 **준비된 exploit 도구**가 입력되어 있습니다. 새 자원을 넣으려면 **Type of resource to add**에서 유형을 고른 뒤 **Add**를 누릅니다. 자격·장비의 적용 대상이 맞는지 확인하세요. 장비 보유와 특정 목표에 대한 접촉은 별도 조건입니다.

## 6. 공격 그래프 계산하고 읽기

왼쪽 **Attack graph**로 이동해 **Calculate graph**를 누릅니다. 계산이 끝나면 목표 도달 여부와 기법·전제의 연결이 표시됩니다.

![OPS-SAT 예시의 계산된 공격 그래프](assets/screenshots/05-attack-graph.png)

- **Logic graph:** SPARTA 기법, 보조 규칙, 입력 사실이 어떻게 목표에 도달하는지 확인합니다. AND는 전제가 모두 필요하고 OR는 여러 도출 방법 중 하나를 뜻합니다.
- **DFD path:** 이번 증명에 사용된 요소와 데이터 흐름을 진한 선으로 확인합니다.
- **Path priority:** 도출된 경로의 우선순위를 확인합니다.

![공격 증명에 사용된 DFD 흐름](assets/screenshots/06-dfd-path.png)

상단 **Download static.P**로 현재 입력에서 생성된 MulVAL 사실을 내려받을 수 있습니다. **Goal not reached**가 나오면 현재 입력과 규칙으로 선택한 목표가 도출되지 않았다는 뜻입니다.

## 빈 프로젝트로 직접 시작하기

**Open → New blank project**를 선택합니다. **System DFD**에서 위성·지상국 영역을 추가하고 오른쪽 스텐실의 요소를 끌어다 놓거나 더블 클릭해 배치한 다음, 화살표로 데이터 흐름을 연결합니다. 요소·흐름의 속성과 Entry·Target·IMP 목표를 정하고 위 순서대로 Scenario와 Attacker assumptions를 채워 그래프를 계산합니다.

**Save**는 현재 브라우저에 프로젝트를 저장합니다. **Export**는 다른 컴퓨터에서 다시 열 수 있는 프로젝트 JSON을 내려받습니다. `static.P`는 계산용으로 생성되는 입력이므로, 수정 가능한 프로젝트를 보관하려면 JSON을 내보내세요.
