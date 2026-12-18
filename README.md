# SatVAL

SatVAL은 위성·지상 시스템의 공격 경로를 살펴보는 로컬 웹 도구입니다. 데이터 흐름도(DFD)에 위성, 지상국, 내부 구성요소와 데이터 흐름을 그린 다음 시나리오와 공격자의 초기 자원을 입력합니다. 도구는 이 입력으로 `static.P`를 만들고, SPARTA 기반 MulVAL 규칙을 실행해 선택한 목표까지의 공격 그래프를 보여줍니다.

한 프로젝트에 여러 위성과 지상국을 배치할 수 있습니다. **접촉 계산 ON**은 시각·궤도·지상국 위치·RF 입력으로 위성 링크를 판정합니다. **OFF**는 DFD에 그린 위성 링크를 시나리오 가정으로 사용하며, 실제 접촉이 확인되었다는 뜻은 아닙니다.

## 실행

Windows 기준으로 Python 3.10 이상, Node.js 22.12 이상, pnpm 11, Docker Desktop이 필요합니다. Docker Desktop을 실행한 뒤 PowerShell에서 다음 명령을 실행하세요.

```powershell
git clone https://github.com/jje0n9/satval.git
cd satval
docker pull wilbercui/mulval
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-web.txt
cd web
pnpm install --frozen-lockfile
pnpm build
cd ..
.\.venv\Scripts\python.exe -m satval_web
```

브라우저에서 <http://127.0.0.1:8765>를 여세요. 설치를 마친 뒤에는 저장소 루트의 `start-editor.cmd`로 서버를 다시 실행할 수 있습니다. Docker 이미지와 Docker Desktop은 공격 그래프 계산에 필요합니다.

## 화면별 사용 방법

### 1. System DFD

위성·지상국 등의 영역을 추가하고, 오른쪽 스텐실에서 구성요소를 끌어다 놓거나 더블 클릭해 배치합니다. 요소를 선택하면 이름과 해당 요소의 속성을 편집할 수 있습니다. 데이터 흐름 화살표에는 방향과 전달 데이터 종류를 지정합니다.

예를 들어 지상 송수신기, 위성 통신 모듈, 명령·데이터 처리 요소를 놓고 다음 흐름을 그릴 수 있습니다.

```text
지상 송수신기 --[상향링크 · 명령]--> 위성 통신 모듈
위성 통신 모듈 --[내부 흐름 · 명령]--> 명령·데이터 처리 요소
위성 통신 모듈 --[하향링크 · 상태 데이터]--> 지상 송수신기
```

DFD에서 **Entry**(공격 시작 요소), **Target**(영향을 확인할 요소), **최종 IMP 목표**를 선택합니다. Entry 지정만으로 공격자에게 접근 권한이 생기지는 않습니다. 위성 영역에서는 시작 모드(Pre-launch, Operational, Safe)를 지정할 수 있습니다. 이 화면의 접촉 계산 스위치에서 ON 또는 OFF를 선택하세요.

### 2. Scenario

DFD에서 지정한 Entry, Target, IMP 목표를 확인합니다. 접촉 계산이 ON이면 분석 시작·종료 시각(UTC), 위성의 TLE 두 줄, 지상국의 위도·경도, 해당 상향·하향·교차링크의 RF 조건을 입력합니다. 분석할 위성 링크에 필요한 값만 입력하면 됩니다. 접촉 계산이 OFF이면 궤도·위치·시간에 따른 링크 판정 입력은 잠깁니다.

### 3. Attacker assumptions

시나리오 **시작 시점**에 공격자가 보유한 장비·자산·권한을 선택합니다. 예를 들어 RF 송신기, 수신기, 자격증명, exploit 도구, 지상국 서비스 이용 권한 등을 입력하고 적용 대상 요소·흐름·권한 범위를 지정합니다. 장비를 보유한다는 사실과 특정 목표에 도달할 수 있다는 사실은 별개입니다.

### 4. Attack graph

앞의 입력을 확인한 뒤 **Calculate graph**를 실행합니다. 결과 화면에서 SPARTA 기법과 보조 규칙이 어떤 전제와 연결되는지, 선택한 목표에 도달하는 경로가 무엇인지 볼 수 있습니다. DFD 경로 화면에서는 관련 요소와 흐름을 확인할 수 있습니다. 생성된 `static.P`도 내려받을 수 있습니다. 목표가 미도달이면 현재 입력과 규칙으로 그 목표가 도출되지 않았다는 뜻입니다.

## 예시 프로젝트

**Open → Example project → OPS-SAT security demonstration**을 선택하세요. 이 예시는 [ESA가 소개한 OPS-SAT 궤도상 보안 시연](https://www.esa.int/Enabling_Support/Operations/ESA_oversees_in-orbit_cybersecurity_demonstration)과 [시연 발표 자료](https://9332937.fs1.hubspotusercontent-na1.net/hubfs/9332937/Hack%20CYSAT%20Thal%C3%A8s.pdf?_hsmi=258058261)를 토대로 구성한 논리적 DFD와 공격자 가정을 보여줍니다. 공개 자료에 정확한 접촉 시각과 지상국 위치가 없어 접촉 계산은 OFF입니다. 따라서 예시의 위성 링크는 물리 접촉 검증 결과가 아닙니다. 편집 가능한 원본은 [`examples/projects/c3-opsat-evidence.satval-v2.json`](examples/projects/c3-opsat-evidence.satval-v2.json)에 있습니다.

**Save**는 현재 브라우저에 프로젝트를 저장합니다. **Export**는 다른 컴퓨터에서 다시 열 수 있는 프로젝트 JSON을 내려받습니다. `static.P`는 규칙 엔진에 전달되는 생성 입력이며, 편집 가능한 프로젝트 JSON과 용도가 다릅니다.
