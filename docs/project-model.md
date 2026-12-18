# 프로젝트 모델과 DFD ↔ static.P 변환

## 구현 범위

저장소 기준 커밋은 `d2566fe74505f558142e4a2df743cff6a0a18196`이다.
파일↔프로젝트 모델 변환, 브라우저 편집, 코드 역변환과 물리 연결 표시를 구현했다.
자동 목표 선택과 SQLite 규칙 관리는 후속 단계다.

현재 가능한 기능:

- 기존 `static.P`와 `scenario.yaml` 및 YAML 참조 파일 가져오기.
- 모델의 노드·컴포넌트 소속·명시한 연결을 DFD용 데이터로 조회.
- Python API로 노드·연결·fact·Entry·명시적 공격 목표 수정.
- `.satval.json`에 모델, 배치, 표시 이름, 신뢰 경계, 분석 대상 저장·복원.
- 기존 엔진이 읽는 `.P`와 참조 파일이 필요 없는 YAML로 내보내기.
- 입력 오류, 알 수 없는 predicate, 도형에 대응하지 않는 구문 진단.
- 코드 편집→DFD 갱신, 배치·경계·흐름 라벨을 포함한 static.P 왕복 복원.
- 실제 전처리 결과의 RF·ISL 연결 표시, 일반 Data flow 보존 및 분석 범위 안내.

SQLite DB 파일은 아직 생성하지 않는다. 규칙 DB 단계에서 도입하며 DBeaver로
연결할 수 있도록 일반 SQLite 파일을 사용할 예정이다.

## 설치와 사용

저장소 루트에서 실행한다. 분석에는 Docker Desktop과 `wilbercui/mulval` 이미지가 필요하다.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
docker pull wilbercui/mulval
```

기존 입력을 프로젝트로 가져온다.

```powershell
.\.venv\Scripts\python.exe -m satval_project import --static examples\e01_rf_replay_from_scratch\static.P --scenario examples\e01_rf_replay_from_scratch\scenario.yaml --out examples\output\my_project.satval.json
```

프로젝트를 확인·검증하고 파일로 내보낸다.

```powershell
.\.venv\Scripts\python.exe -m satval_project inspect examples\output\my_project.satval.json
.\.venv\Scripts\python.exe -m satval_project validate examples\output\my_project.satval.json
.\.venv\Scripts\python.exe -m satval_project export examples\output\my_project.satval.json --out-dir examples\output\my_project_inputs
.\.venv\Scripts\python.exe run_pipeline.py --static examples\output\my_project_inputs\static.P --scenario examples\output\my_project_inputs\scenario.yaml --out-dir examples\output\my_project_run --skip-graph-pdf
```

`import`와 `export`는 기존 파일을 기본적으로 덮어쓰지 않는다. 생성 파일을
의도적으로 갱신할 때만 `--force`를 사용한다. `validate`는 오류가 있으면 종료 코드 2를 반환한다.
입력 파일의 경로는 현재 CLI의 Docker 마운트 조건에 맞게 저장소 안에 둔다.

두 예제의 저장된 프로젝트는 `examples/projects/e01.satval.json`,
`examples/projects/e02.satval.json`이다. 브라우저 또는 `inspect` 명령과 아래 Python API로
모델을 확인·수정할 수 있다.

## 공통 모델 계약

`schema_version`은 현재 정수 `1`이다. 지원하지 않는 버전은 읽기를 거부한다.

| 필드 | 역할 |
|---|---|
| `statements` | ID, 원문, predicate와 인자를 가진 구조화된 static fact/목표 |
| `scenario` | 참조 파일을 해소한 물리 조건. 장비별 설정은 `entities`에 보관 |
| `diagram` | 노드 표시 이름·종류·좌표, 신뢰 경계, viewport |
| `analysis.target_ids` | 화면에서 선택한 대상 자산 |
| `provenance` | 원본 이름·해시와 YAML 원문 |
| `extensions` | 사용자 정의 추가 메타데이터 |

노드와 연결은 `statements`와 `scenario`에서 `graph()`로 도출한다.
별도의 편집 가능한 그래프 사본과 fact 사본을 동시에 유지하지 않는다.
UI는 편집 API를 통해 공통 모델을 갱신하고 `graph()`를 다시 표시한다.
표시 이름과 좌표는 분석용 ID나 생성 fact를 바꾸지 않는다.

`graph()`의 `flows`는 선언한 `internalBusConnection`, `hacl`과 별도 설계 주석을 포함한다.
`compLink`는 `relationships`에 분리되며, 지상국·위성 영역의 운용 관계 속성으로 편집한다.
화면의 연결선으로 표시하지 않아도 원본 사실과 `static.P` 왕복 변환은 유지된다.
RF/ISL endpoint가 있다는 이유만으로 통신 가능선을 생성하지 않는다. 실제 통신
가능성은 `satval_web.physical`에서 기존 물리 엔진을 실행해 별도 화면 레이어로 제공한다.

프로젝트는 완성 전에도 저장할 수 있다. 실행용 파일 내보내기 시에는 위성 TLE,
시간 범위와 양의 시간 간격, 좌표·주파수, 참조, 선언된 인자 개수 등을 검증한다.
신뢰 경계는 시각적 메타데이터이며 인증·격리 fact를 자동으로 생성하지 않는다.

## Python 편집 API

```python
from pathlib import Path
from satval_project import load_project

project = load_project(Path("examples/projects/e02.satval.json"))
project.diagram["nodes"]["relay_rf_frontend"].update(
    label="중계 위성 RF 수신부", x=300, y=180
)

# 속성 패널은 graph()의 fact_ids를 사용해 정확한 fact를 수정할 수 있다.
auth = next(s for s in project.facts
            if s.fact.predicate == "protocolAuthService")
project.replace_fact(
    auth.id,
    "protocolAuthService(relay_rf_frontend, uplink, ccsds_tc, enabled)."
)
project.set_entry("red_team")
project.set_target(
    "target_payload_gateway",
    goals=["lateralMovementComp(red_team, relay_isl_router, sat_relay, target_payload_gateway, sat_target)"]
)
project.save(Path("examples/output/edited.satval.json"))
project.export_inputs(Path("examples/output/edited_inputs"))
```

새 모델은 `Project(name, scenario=...)`로 시작한다. `add_node()`로 위성·지상국·공격자·
컴포넌트를 추가하고, `add_flow()`로 내부 버스나 네트워크 접근을 추가한다.
보안 속성은 `add_fact()`와 `replace_fact()`로 설정한다. 장비의 물리 설정은
`scenario.entities`에서 수정한다. 현재는 자동으로 위협 목표를 선택하지 않으므로
`set_target()`에 명시적 목표를 전달한다.

## 보존 범위와 제한

- 수정하지 않은 static 문장의 순서·주석·표현을 보존한다. 파일 읽기/쓰기 과정에서
  BOM과 줄바꿈 방식은 정규화될 수 있다.
- 일반 fact와 중첩된 목표 term을 구조화한다. 전체 Prolog 문법을 해석하는 도구는 아니다.
  규칙·directive·리스트 등 지원하지 않는 문장은 원문으로 유지하며 진단한다.
- 알 수 없는 fact도 내보내기에 포함한다. DFD에 대응하는 자산이 없으면 경고한다.
- 개별 fact를 수정하면 해당 문장만 다시 작성한다. 수정한 문장 내부의 주석은
  재작성 과정에서 없어질 수 있고, 문장 앞 주석은 유지한다.
- YAML은 키·값을 보존하여 inline 형식으로 내보낸다. YAML 주석·앵커 표기·원래 파일
  분할은 출력 파일에 재현하지 않지만, 입력 YAML 원문은 프로젝트에 보관한다.
- YAML 중복 키, 순환 alias, `include`와 `entities`의 동시 사용은 모호하므로 거부한다.
- `export_static()`/내보내기는 원래 실행 문장 뒤에 `% @satval-dfd-v1` 주석을 추가한다.
  주석은 base64url JSON이며 DFD 배치·경계·라벨·선 경로·분석 대상 선택·fact ID 대응을 보관한다.
  `.P`와 YAML만 다시 가져와도 이 정보를 복원한다. `.satval.json`은 provenance와 extensions까지
  포함하는 전체 프로젝트 형식이다. 주석 없는 기존 `.P`는 배치를 자동 생성한다.
- 실제 `.P` 문장이 정본이다. 주석에 기록된 fact 대응은 시각적 ID 보존에만 쓰며,
  외부 코드 수정이나 `static_source` 편집을 이전 값으로 되돌리지 않는다.
- 소속 없이 연결·기능만 선언된 자산도 규칙의 자산 인자 정의를 통해 노드로 복원한다.
  알 수 없는 구문은 그대로 보관하며 임의의 프로토콜·접근 권한·취약점은 만들지 않는다.
- 설계선은 통신 종류나 `analysis_excluded`를 지정하지 않아도 내보내기·분석이 가능하다.
  일반 흐름은 `logical`, RF·ISL은 `scenario`, 명시적 주석은 `annotation`, 사실은 `static`으로 보고한다.
  `logical` 선만으로 접근 사실을 만들지 않으며 결과의 `connection_coverage`에 범위를 기록한다.
  신뢰 경계 자체에 대응하는 기존 분석 predicate는 없으므로 시각적 주석으로 보존한다.
- 현재 가져오기에서 Target을 자동 표시하는 목표는 `satval_project/goals.py`의 선택형 목표 8개와
  `lateralMovementComp`이다. 다른 목표도 원문·구조를 보존하며, 선택 자산은 명시적으로 설정한다.
- 기존 엔진의 단일 물리 공격자, 최대 한 지상국, 여러 위성 구조를 유지한다.

## 검증과 재현

```powershell
.\.venv\Scripts\python.exe -m pytest -q --basetemp examples\output\pytest
.\.venv\Scripts\python.exe -m satval_project.verify --with-mulval --through-editor --out-dir examples/output/dfd_roundtrip_verification
```

Docker 없이 전처리까지만 비교하려면 `--with-mulval`을 생략한다.
검증 과정의 로그, 원본/변환본 실행 결과, 환경 정보는
위 명령에서는 `examples/output/dfd_roundtrip_verification`에 저장한다.
`--through-editor`는 웹 API를 통한 편집·복원·내보내기·재가져오기와 계산 연결까지 검증한다.
2026-11-04 실제 Docker 분석 비교 결과는 다음과 같다.

| 예제 | 그래프 노드 | 그래프 간선 | 원시 proof scenario | 고유 공격 시나리오 |
|---|---:|---:|---:|---:|
| e01 RF 재전송 | 96 | 169 | 176 | 15 |
| e02 위성 간 이동 | 110 | 196 | 4,284 | 8 |

두 예제에서 저장·복원된 프로젝트, static 입력, 엔진이 읽은 물리 설정, 생성 fact,
RF·시간 근거, 그래프, 선택된 AND/OR 추론 근거, 위험도가 일치했다.
편집기에서 표시 이름·배치·경로를 바꾸고 분석 속성의 수정·복원을 수행한 뒤,
주석이 포함된 static.P와 YAML을 재가져와 DFD와 계산된 RF·ISL 연결이 같은지도 확인했다.
그래프 비교는 숫자 노드 ID가 아니라 노드 내용과 간선 관계를 기준으로 한다.
검증 환경과 이미지 digest는 `verification.json`에 기록한다.
호스트 Graphviz가 없어 PDF 렌더링은 이번 검증에서 제외했다.

이 공통 모델을 사용하는 DFD 편집 화면과 속성 입력 폼은
[브라우저 편집기 안내](browser-editor.md)에 설명되어 있다. 스키마 v1의 선택 필드인
`diagram.nodes[id].model_node`는 별도 엔진 fact가 없는 표준 DFD 요소를,
`diagram.flows`는 설계 목적의 데이터/RF/ISL 흐름을 보관한다. 기존 프로젝트와 입력 변환은 호환된다.
