"""Audit every active graph leaf against the new primitive producer contract.

The legacy graph is a schematic source. Its C03-C06 labels are deliberately
overlaid with current producer evidence, not rewritten in place.
"""
from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
import re

from sparta_rules.static_generator import PREDICATE_ARITY


ROOT = Path(__file__).resolve().parents[1]
GRAPH = ROOT / "tmp/sparta-xlsx-review-20261202/graph-static-contract-v3.json"
SCHEMA = ROOT / "tmp/sparta-xlsx-review-20261202/static-schema-v3.json"
DECLARATIONS = ROOT / "sparta_rules/primitive_declarations.P"
EXAMPLE = ROOT / "tests/fixtures/legacy/sparta_static_demo/static.P"
OUTPUT_JSON = ROOT / "sparta_rules/primitive_readiness.json"
OUTPUT_MD = ROOT / "docs/sparta-primitive-readiness.md"


# status: ready = a concrete producer exists; conditional = producer only for
# explicitly verified branch; gap = a required result has no sound producer.
# Neither ready nor conditional means that a SPARTA attack result was achieved.
CODE_AUDIT = {
    "A01": ("ready", "entryPoint/1, attackGoal/1", "DFD 객체로 Entry와 목표를 검증하고 목표는 meta 질의로 둔다."),
    "A02": ("conditional", "initialControl/2, link/4", "초기 RF 수신기는 표현되지만 현재 접촉 계산은 공격자 공통 RF 프로필 하나를 쓴다."),
    "A03": ("conditional", "initialControl/2, link/4", "초기 RF 송신기는 표현되지만 자원별 독립 위치·RF 프로필은 아직 없다."),
    "A04": ("conditional", "initialControl/2, link/4", "상향은 위성 수신기, 하향은 지상 수신기와 같은 시점에 접촉해야 한다. 프레임·방해 성공은 만들지 않는다."),
    "A05": ("gap", "initialControl/2; PNT 신호 전달 계산 없음", "제어 신호 스푸퍼의 상향 접촉은 가능하지만 PNT environment_signal의 실제 전달 기회는 계산되지 않는다."),
    "A06": ("conditional", "initialControl/2, toolTargetRole/2", "초기 도구와 대상 역할은 나오지만 실제 빌드 결함의 적용·성공은 증명하지 않는다."),
    "A07": ("conditional", "initialControl/2, physicalOpportunity/3", "레이저·HPM 종류와 시선·거리·목표 지향 설정이 있는 경우만 물리 기회를 낸다."),
    "A08": ("conditional", "initialControl/2, physicalOpportunity/3", "운동에너지 자산과 거리·시선·상대속도 한계를 검사하지만 충돌 성공은 아니다."),
    "A09": ("gap", "initialControl/2; 기만 자산 관측 계산 없음", "초기 궤도 자산은 표현되나 기만 자산이 조기경보 센서의 시야·서명 조건을 충족하는지 계산하지 않는다."),
    "A10": ("ready", "initialControl/2, serviceRightScope/3", "초기 서비스 이용권과 그 사용 범위를 별도로 출력한다."),
    "A11": ("conditional", "initialControl/2, credentialScope/3", "초기 자격의 지정 범위만 출력한다. 실제 로그인 결과는 선행 TECH 또는 후속 rule이다."),
    "A12": ("ready", "procurementOption/3", "조달 경로만 출력하며 초기 통제와 같은 자원 ID를 중복 사용하지 못하게 검증한다."),
    "C01": ("conditional", "link/4", "RF 신호·프레임 접촉은 계산한다. 광 지향과 자원별 RF 프로필은 아직 미해결이다."),
    "C02": ("conditional", "link/4", "위성 간 거리·시선·ISL 프로필을 사용한다. 광 교차링크의 실제 지향은 계산하지 않는다."),
    "C03": ("ready", "flow/3, carries/2, func/2, link/4", "지상 방향·자료 종류·중간 전달 기능을 검사해 직접 Flow 또는 Route ID의 link를 만든다."),
    "C04": ("ready", "groundRole/3, link/4", "임무 역할·지상국 운용 창·SatVAL 접촉을 같은 지상국과 위성에 결합한다."),
    "C05": ("conditional", "physicalOpportunity/3", "지원하는 물리 종류의 위치·거리·시선과 선택된 인터페이스를 검사한다. 기만 센서 시야는 미지원이다."),
    "C06": ("conditional", "sideChannelObservable/3 derived", "계측 장비 통제·물리 기회·같은 처리 요소의 노출을 규칙에서 결합한다. MulVAL 실행 검증은 아직 없다."),
    "S01": ("conditional", "asset/2, componentOf/2, role/2, func/2", "JSON 구조는 출력되지만 원본 TMT 35개 스텐실에서 기본 역할·기능을 자동 매핑하는 UI 연결은 없다."),
    "S02": ("ready", "flow/3, flowKind/2, carries/2", "DFD 화살표의 방향·유형·내용을 분리해 출력한다."),
    "S04": ("ready", "initialMode/2", "시작 모드는 요소가 아니라 위성 ID에 붙는다."),
    "S05": ("conditional", "func/2 및 선행 derived 결과", "34개 TECH의 직접 명령 가지에서만 구체 동작을 읽는다. 기능 사실만으로 명령 수락을 만들지 않는다."),
    "S06": ("ready", "flowProtection/3", "명령 흐름의 인증 사용·미사용만 출력하고 미확인은 생략한다."),
    "S07": ("ready", "stores/3, publiclyAvailable/2", "자료 존재·공개 출처는 출력하지만 공격자 열람·확보로 승격하지 않는다."),
    "S10": ("ready", "func/2, stores/3", "FDIR·감시·기록 기능과 저장 데이터 종류를 분리한다."),
    "S11": ("ready", "func/2", "선택한 이미지·파일·테이블 적재 기능만 출력한다."),
    "S12": ("conditional", "initialMode/2, safeCallable/2, safeModeFeature/2", "Safe 시작 상태와 확인된 추가 기능·보호 차이를 구분한다."),
    "S13": ("ready", "componentOf/2, operatedBy/2, flow/3", "호스트 위성 소속과 다른 운영 주체를 분리한다."),
    "S14": ("ready", "groundRole/3", "주·예비·제공자 역할이 실제 지상국과 위성 ID에 연결되는지 검증한다."),
    "S15": ("ready", "func/2, stores/3, flow/3, carries/2", "AI 모델 소비 기능·자료 저장·입력 흐름을 각각 표시한다."),
    "S16": ("ready", "stores/3, records/3", "저장 자료가 실제로 선택된 경우에만 원본 흐름 기록을 출력한다."),
    "S17": ("conditional", "flowKind/2, carries/2, link/4", "상·하향 설계 흐름은 출력한다. 실제 RF 접촉은 시나리오 계산이 있어야 한다."),
    "S18": ("conditional", "link/4", "대역·변조·파형은 SatVAL 계산에서 비교한다. 공격 자원별 프로필 구분은 아직 없다."),
    "S19": ("conditional", "flowKind/2, link/4", "교차링크 설계는 출력한다. 실제 광 지향이 필요한 가지는 미해결이다."),
    "S20": ("conditional", "hasInterface/2, physicalOpportunity/3", "대상 인터페이스와 물리 접근을 별도로 확인한 가지에만 적용한다."),
    "S21": ("ready", "func/2, flow/3, carries/2", "센서·추적·액추에이터 기능과 실제 입력 화살표를 표현한다."),
    "S22": ("ready", "componentOf/2, stores/3, flow/3, carries/2", "협력기관 자료의 존재·소속·피드를 표현하되 공격자 확보로 간주하지 않는다."),
    "S23": ("conditional", "initialControl/2 또는 RD derived", "초기 계측기 보유와 나중에 획득한 통제를 나눈다."),
    "S25": ("conditional", "func/2, flow/3, carries/2", "PNT·시간원 기능과 설계 입력은 표현되지만 기만 신호의 실제 전달은 계산되지 않는다."),
    "S26": ("conditional", "hasInterface/2, physicalOpportunity/3", "시험·디버그·도킹 인터페이스는 선택할 수 있지만 물리 기회는 별도 계산이 필요하다."),
    "S27": ("ready", "flow/3, carries/2, flowProtection/3", "버스 흐름과 송신원 인증 상태를 분리한다."),
    "S28": ("ready", "scenarioEvent/2", "선택한 외부 사건만 출력하고 방어자의 실제 주의 분산을 만들지 않는다."),
    "S30": ("ready", "flowProtection/3", "내용 암호화의 확인된 상태만 흐름에 출력한다."),
    "S31": ("conditional", "authProcessorFor/2", "실제로 명령을 실어 나르는 흐름과 해당 인증 처리 요소를 명시한 가지에만 출력한다."),
}


def _declared() -> dict[str, int]:
    pattern = re.compile(r"primitive\((\w+)\(([^()]*)\)\)\.")
    return {name: len(args.split(",")) for name, args in pattern.findall(DECLARATIONS.read_text(encoding="utf-8"))}


def main() -> None:
    graph = json.loads(GRAPH.read_text(encoding="utf-8"))
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    if len(schema["fields"]) != 33:
        raise ValueError("The reviewed UI field catalogue changed; repeat the audit")
    active = {code for code, row in graph["static_code_decisions"].items()
              if row["decision"] != "retire"} | set(graph["added_static_code"])
    if active != set(CODE_AUDIT):
        raise ValueError(f"Unreviewed active codes: {sorted(active - set(CODE_AUDIT))}; "
                         f"extra reviews: {sorted(set(CODE_AUDIT) - active)}")
    if active != set(schema["source_code_to_fields"]):
        raise ValueError("Graph and UI source-code coverage disagree")
    referenced = {code for path in graph["paths"] for code in path.get("referenced_codes", [])
                  if re.fullmatch(r"[ACS]\d{2}", code)}
    if not referenced <= active:
        raise ValueError(f"Graph paths reference retired or unknown leaf codes: {sorted(referenced-active)}")
    declared = _declared()
    if declared != PREDICATE_ARITY:
        raise ValueError("Primitive declarations and static generator arities disagree")
    fact_re = re.compile(r"^(\w+)\((.*)\)\.$")
    for line in EXAMPLE.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("%") or line.startswith("attackGoal("):
            continue
        match = fact_re.fullmatch(line)
        if not match or declared.get(match.group(1)) != len(match.group(2).split(",")):
            raise ValueError(f"Example fact has no matching primitive declaration: {line}")
    rows = []
    for code in sorted(active):
        status, predicates, reason = CODE_AUDIT[code]
        rows.append({"code": code, "status": status, "predicates": predicates,
                     "reason": reason, "ui_fields": schema["source_code_to_fields"][code]})
    counts = dict(Counter(row["status"] for row in rows))
    report = {
        "scope": "44 active graph leaf codes; excludes retired S03/S08/S09/S29",
        "source_graph": str(GRAPH.relative_to(ROOT)),
        "graph_paths": len(graph["paths"]),
        "path_referenced_leaf_codes": len(referenced),
        "primitive_count": len(declared),
        "producer_arity_match": True,
        "status_counts": counts,
        "rows": rows,
        "blocking_findings": [
            "A05 PNT/control spoofing delivery lacks a verified environment-signal contact producer.",
            "A09 decoy signature inside a target early-warning sensor field of view lacks a verified producer.",
            "Optical crosslink pointing is unresolved; no optical link fact is emitted.",
            "The current TMT stencil UI does not export the reviewed JSON contract or its default role/func map.",
            "link/4 compresses contact time; cross-link attack chains need a separate chronological path check before success is claimed.",
        ],
    }
    OUTPUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = ["# SPARTA primitive 전체 말단 재검토", "",
             "기준: 기존 그래프의 활성 시작 코드 44개, 새 선언 27개, 화면 입력 스키마 33개 항목, 생성기 및 실제 출력 예시를 대조했다. `ready`는 **입력 사실 생산자가 있음**을 뜻하며 공격 성공이 아니다. `conditional`은 특정 입력·계산·선행 결과가 있어야 하고, `gap`은 해당 공격 가지를 참으로 만들 근거 있는 생산자가 아직 없다는 뜻이다.", "",
             f"결과: ready {counts.get('ready',0)}개, conditional {counts.get('conditional',0)}개, gap {counts.get('gap',0)}개. 선언 27개는 생성기의 이름·인자 수와 모두 일치했고 예시 `static.P`의 fact도 선언 안에 있다.", "",
             "| 말단 코드 | 판정 | 사용할 사실 | 확인 결과 |", "| --- | --- | --- | --- |"]
    for row in rows:
        lines.append(f"| {row['code']} | {row['status']} | `{row['predicates']}` | {row['reason']} |")
    lines.extend(["", "## rule 작성 전 경계", "",
                  "- `A05`와 `A09`의 계산 누락을 정당화하려고 `link`나 `physicalOpportunity`를 임의로 입력하지 않는다. 이 가지는 미충족으로 남긴다.",
                  "- 광 교차링크, 각 공격 장비의 독립 RF 프로필, 조기경보 센서의 관측 범위는 현행 SatVAL 계산이 검증하지 않는다.",
                  "- `link/4`는 분석 창 안에 **한 번 이상** 접촉했다는 사실이다. 서로 다른 링크가 공격 순서에 맞는지 증거 JSON의 시각으로 검증하기 전에는 연속 공격 경로의 성공으로 읽지 않는다. 창별 그래프 노드를 만들지 않는다는 UI 결정과 별개인 검증 단계다.",
                  "- 기존 그래프 JSON의 C03~C06 표기는 구현 전 판본이다. [현재 생성 기준](sparta-static-p-generation.md)과 [S05 TECH별 수정](sparta-primitive-closure.md)을 우선 적용해야 한다. 이전 1,246개 조건부 경로를 그대로 MulVAL rule로 변환하지 않는다.",
                  "- 현재 생성기의 입력은 DFD를 나타내는 JSON이다. 실제 MS-TMT 35개 스텐실을 끌어 놓는 화면에서 기본 `role/2`·`func/2`까지 자동 내보내는 연결은 아직 확인되지 않았다.",
                  "", "## 다음 단계의 rule 계약", "",
                  "primitive는 시나리오 시작 사실로만 쓰고, `R01` 같은 접근·열람·사본·명령 수락 상태와 TECH·IMP 결과는 `derived`로 선언한다. 각 rule의 결론은 같은 요소·위성·자료·Flow ID를 본문의 조건과 공유해야 한다. OR는 별도 절로, 선행 TECH 결과의 대안은 별도 생산 절로 둔다. 근거 문장·신뢰도 H/M/L·음성 반례를 각 절에 붙인다. `gap` 가지는 해당 생산자를 구현·검증할 때까지 rule 본문에서 성공으로 쓰지 않는다.", ""])
    OUTPUT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"audited {len(rows)} leaf codes, {len(declared)} primitives: {counts}")


if __name__ == "__main__":
    main()
