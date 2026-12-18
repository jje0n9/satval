"""Check the old S05 guard against all affected SPARTA descriptions.

This is a graph/primitive audit, not a MulVAL interaction-rule generator.
It preserves the v3 graph and writes a v4 condition overlay for rule authoring.
"""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "workspace_data/sparta_audit_2026-11-05/official-index.json"
GRAPH = ROOT / "tmp/sparta-xlsx-review-20261202/graph-static-contract-v3.json"
OUTPUT = ROOT / "sparta_rules/primitive_closure_v4.json"
REPORT = ROOT / "docs/sparta-primitive-closure.md"


# Category: previous_valid_command, direct_command, alternative_methods,
# safe_specific, or actual_design_flaw.  Every excerpt is checked verbatim.
S05_ROWS = [
    ("EX-0001.01", "previously accepted by the spacecraft", "previous_valid_command", "R08(complete prior command);(R11 OR R12);acceptance is a conditional outcome"),
    ("EXF-0001", "re-sends previously valid commands or procedures", "previous_valid_command", "R14(same accepted replay with data-send effect);R09(capturable downlink);R16(effect identified)"),
    ("IA-0007.02", "use a compromised, mission-owned ground system to transmit", "direct_command", "R01(same mission ground command process controlled);S02(command path);S14(same mission);C01"),
    ("IA-0010", "enables contingency dictionaries or maintenance procedures", "safe_specific", "R30(same satellite Safe);R04(same command path);S12(verified Safe difference);acceptance is a conditional outcome"),
    ("EX-0012.01", "target the internal registers", "alternative_methods", "R05(same register command) OR R06(same register or FSW control)"),
    ("EX-0012.02", "rewrite the maps that tell software where to send", "alternative_methods", "R03(same routing table write) OR R05(same routing command) OR R06(same routing control)"),
    ("EX-0012.03", "legitimate direct-memory commands or load services", "direct_command", "CMD(same direct-memory command) OR (R03(same load-service write);S11(actual load function))"),
    ("EX-0012.04", "By altering these mappings", "alternative_methods", "R03(same subscriber table write) OR R05(same table command) OR R06(same subscription control)"),
    ("EX-0012.05", "target these parameters and associated tables", "alternative_methods", "R03(same schedule table write) OR R05(same scheduling command) OR R06(same scheduler control)"),
    ("EX-0012.06", "Payload data, and the metadata that gives it meaning, can be altered in place", "alternative_methods", "R03(same payload data write) OR R06(same onboard data control)"),
    ("EX-0012.07", "False pressure or temperature readings can cause autonomous venting or lockouts", "alternative_methods", "R03(same propulsion parameters) OR R05(same propulsion command) OR R06(same propulsion control) OR prior false-sensor-data result"),
    ("EX-0012.08", "Editing these values skews estimation or control", "alternative_methods", "R03(same ADCS parameters) OR R05(same ADCS command) OR R06(same ADCS control)"),
    ("EX-0012.09", "Adversaries alter parameters and sensed values", "alternative_methods", "R03(same power parameters) OR R05(same power command) OR R06(same power control) OR prior false-sensor-data result"),
    ("EX-0012.10", "Edits to these artifacts reshape control and visibility", "alternative_methods", "R03(same C&DH tables) OR R05(same C&DH command) OR R06(same C&DH control)"),
    ("EX-0012.11", "hardware WDTs are influenced via control registers, strap pins, or supervisor commands", "alternative_methods", "R03(same WDT settings) OR R05(same supervisor command) OR R06(same WDT control) OR verified physical interface route"),
    ("EX-0012.12", "writing to clock registers, altering time-distribution services", "alternative_methods", "R05(same time command) OR R06(same clock service control) OR prior time-source spoof result"),
    ("EX-0014.01", "Spoofing vectors include manipulating the distributed time service", "alternative_methods", "R06(same time service control) OR R05(same time command) OR (R21;C01;S25 same PNT input)"),
    ("EX-0005.02", "issue low-level device or maintenance commands", "direct_command", "R05(same low-level device command) OR R06(same device gateway control);func(same unit,device_command)"),
    ("PER-0004", "Using authorized rekey commands or key-loading procedures", "direct_command", "R05(same rekey command) OR R06(same key-load procedure control);func(same unit,rekey)"),
    ("DE-0001", "Techniques range from patching or bypassing checks", "alternative_methods", "R03(same FDIR parameter table) OR R05(same FDIR command) OR R06(same FDIR code/publisher control)"),
    ("DE-0002.03", "Methods include disabling or pausing telemetry publishers", "alternative_methods", "R03(same telemetry configuration) OR R05(same telemetry mode command) OR R06(same publisher/transmitter control)"),
    ("DE-0003.01", "zeroing, freezing, or selectively decrementing the VCC", "alternative_methods", "R03(same counter record) OR R05(same counter/maintenance command) OR R06(same counter/telemetry control)"),
    ("DE-0003.02", "suppresses increments, periodically clears the value", "alternative_methods", "R03(same counter record) OR R05(same counter command) OR R06(same counter/telemetry control)"),
    ("DE-0003.03", "toggling receiver enable states", "alternative_methods", "R05(same receiver command) OR R06(same receiver configuration control)"),
    ("DE-0003.04", "Targeting values related to the antenna signaling that are modifiable", "alternative_methods", "R05(same receiver-setting command) OR R06(same AGC/configuration control)"),
    ("DE-0003.05", "freezing or clearing lock flags and counters", "alternative_methods", "R03(same lock record) OR R05(same receiver command) OR R06(same lock/threshold control)"),
    ("DE-0003.06", "switching modes or editing the associated parameters", "alternative_methods", "R03(same telemetry configuration) OR R05(same telemetry mode command) OR R06(same telemetry control)"),
    ("DE-0003.07", "Adversaries manipulate these mode controls and selectors", "alternative_methods", "R05(same crypto-mode command) OR R06(same crypto control)"),
    ("DE-0003.08", "editing or pruning these artifacts", "alternative_methods", "R03(same command-history store) OR R06(same logging process control)"),
    ("DE-0003.09", "writing clock registers, altering disciplining sources", "alternative_methods", "R05(same clock command) OR R06(same clock service control) OR prior time-spoof result"),
    ("DE-0003.11", "modifying watchdog parameters", "alternative_methods", "R03(same WDT settings) OR R05(same WDT command) OR R06(same WDT control)"),
    ("DE-0006", "modify the whitelist outright", "alternative_methods", "R03(same whitelist write) OR R06(same whitelist process control);exploit-bypass branch requires matched weakness"),
    ("DE-0010", "generating bursts of benign but high-frequency events", "alternative_methods", "S10(actual finite log);(R04 plus event-generating command function OR R06 chatty-subsystem control);overflow is conditional outcome"),
    ("EX-0005.01", "inherent properties or errata in the hardware/logic design", "actual_design_flaw", "(S26;A01;S04 OR R04;func(same unit,hardware_trigger_by_command));confirmed applicable design flaw required for success"),
]


def main() -> None:
    official = json.loads(SOURCE.read_text(encoding="utf-8"))
    graph = json.loads(GRAPH.read_text(encoding="utf-8"))
    affected = {tid for tid, expression in graph["targets"].items() if "S05" in expression}
    reviewed = {row[0] for row in S05_ROWS}
    assert len(S05_ROWS) == len(reviewed) == len(affected) == 34
    assert reviewed == affected, (sorted(reviewed - affected), sorted(affected - reviewed))

    rows = []
    for tid, quote, category, replacement in S05_ROWS:
        item = official[tid]
        assert quote.lower() in item["description"].lower(), (tid, quote)
        assert "S05" not in replacement, tid
        # CMD is an audit-only branch label for a possible command attempt.
        # R05 denotes an accepted/executed command result and must not be a
        # precondition of the same command technique.
        replacement = replacement.replace("R05(", "CMD(")
        assert "R05(" not in replacement, tid
        rows.append({
            "id": tid,
            "name": item["name"],
            "url": item["url"],
            "source_excerpt": quote,
            "category": category,
            "old_guard": graph["targets"][tid],
            "replacement_condition": replacement,
        })

    overlay = {
        "status": "primitive/technique condition overlay; not executable MulVAL rules",
        "source_graph": str(GRAPH.relative_to(ROOT)).replace("\\", "/"),
        "official_snapshot": str(SOURCE.relative_to(ROOT)).replace("\\", "/"),
        "s05_target_count": len(rows),
        "command_branch_notation": "CMD(Action) is an audit-only OR-branch label: R04 command-submission route AND matching S02 command flow AND func(Unit,Action_by_command). It is not an accepted-command result or a MulVAL predicate.",
        "s05_review": rows,
        "common_condition_corrections": {
            "R04": "Command-submission route or opportunity, not an accepted command or executed effect. R11 and R12 are alternative delivery routes.",
            "R05": "Same-target command accepted and action executed, produced only by the successful outcome of a command TECH such as EX-0001.01, IA-0007.02, or IA-0010. R04 plus flow plus func is insufficient. Do not add S05 as a universal guard.",
            "R11": "R01(same compromised mission-ground command process);S02(same command uplink);S14(same mission);C01(contact). Do not add S05.",
            "R18": "Prepared or acquired exploit/payload, with type and intended target role only. This does not establish an applicable weakness or successful execution.",
            "R19": "Knowledge of a potentially relevant issue. Exact target build and issue match, if established by a TECH result, must be tracked separately.",
        },
        "exploit_route_policy": {
            "tool_only": "No successful compromise outcome from initialControl(Tool,exploit_tool) or toolTargetRole alone.",
            "known_issue_only": "REC-0008.03 issue catalog alone does not prove the target build is affected.",
            "applicable_defect": "A separate target-matched weakness result must be supported by concrete TECH evidence. If unavailable, the success edge is uninstantiated; submission/attempt may still be shown.",
            "authorized_artifact": "A credentialed or already-controlled update/file workflow may stage a malicious artifact without a software flaw; its later effect still needs its own result rule.",
        },
        "calculation_boundary": {
            "C03": "Compute directed DFD ground routes in scenario preprocessing from flow/carries/forwarder function; emit groundPath(Entry,Target,RouteId) plus carries(RouteId,DataKind). No hacl predicate is imported. This denotes delivery opportunity only.",
            "C04": "Reuse SatVAL ground contact windows and compress to link(Station,Sat,FlowId,rf_frame or rf_signal) only for the selected operating station, mission, drawn DFD flow, and verified contact. Current scenario has one ground_station and no activity schedule.",
            "C05": "Keep physicalOpportunity/3 separate from link/4. Reuse position/range/LOS for geometry; verify resource-specific exposure or physical-access conditions from resource type/location, target interface, and scenario. Resource control is joined later in a rule, not assumed by the preprocessor.",
            "C06": "Derive sideChannelObservable/3 only from controlled instrument, explicitly known measurement/exposure path, and C05/test access when needed. A thermal or EM line of sight alone does not prove leakage from an internal authentication processor.",
        },
    }
    exploit_roots = sorted(tid for tid, clauses in graph["roots"].items() if "R18" in str(clauses))
    exploit_targets = sorted(tid for tid, condition in graph["targets"].items() if "R18" in condition)
    assert len(exploit_roots) == 7
    assert len(exploit_targets) == 15 and "EX-0009.03" in exploit_targets
    overlay["exploit_route_policy"]["root_techniques_with_tool_alternative"] = exploit_roots
    overlay["exploit_route_policy"]["known_vulnerability_target"] = "EX-0009.03"
    overlay["exploit_route_policy"]["already_controlled_payload_targets"] = [
        tid for tid in exploit_targets if tid != "EX-0009.03"
    ]
    edge_s05 = [e for e in graph["edges"] if "S05" in e.get("extra_requirements", "")]
    assert len(edge_s05) == 36
    edge_overrides = {
        "E126": ("removed", "Already rejected: credential persistence alone does not produce IMP-0011."),
        "E141": ("approved_load_or_command", "R29(same credential scope);(CMD(same direct-memory command) OR (R03(same approved load-service write);S11(actual load function)))"),
        "E186": ("safe_command_branch", "R30(same Safe context);S12(verified Safe behavior);CMD(same propulsion parameter action)"),
        "E235": ("ground_command_route", "R11(same compromised mission-ground command path)"),
        "E273": ("unproven_command_to_write", "R11 provides a command route only; EX-0012.06 additionally requires a verified same-payload write function and same-target R03 write access or R06 control"),
        "E276": ("event_command_branch", "R04(same command route);func(same command consumer,event_generating_query_or_toggle);S10(actual finite log);overflow remains conditional"),
        "E280": ("unproven_command_to_write", "R11 provides a command route only; DE-0003.08 additionally requires verified command-history editing function and same-target R03 write access or R06 control"),
        "E283": ("unproven_command_to_write", "R11 provides a command route only; DE-0006 additionally requires verified whitelist editing function and same-target R03 write access or R06 control"),
        "E286": ("command_branch_only", "CMD(same crypto-configuration action);successful protection change remains conditional"),
        "E287": ("command_branch_only", "CMD(same communications-configuration action);actual alternate transmission remains conditional"),
        "E289": ("command_flood_branch", "R04(same valid ground command route);S02(same command flow);flood cadence is EX-0013 action"),
        "E290": ("valid_command_flood_branch", "R04(same valid ground command route);S02(same command flow);recognized high-rate messages are EX-0013.01 action"),
    }
    outside_targets = [e for e in edge_s05 if e["target"] not in reviewed]
    assert {e["id"] for e in outside_targets} == {"E126", "E286", "E287", "E289", "E290"}
    edge_rows = []
    for e in edge_s05:
        if e["id"] in edge_overrides:
            category, replacement = edge_overrides[e["id"]]
        else:
            category, replacement = "command_branch_only", "CMD(same target action);other target-method OR branches remain separate"
        assert "S05" not in replacement
        if category == "command_branch_only" and e["target"] in reviewed:
            assert "CMD(" in next(row["replacement_condition"] for row in rows if row["id"] == e["target"]), e["id"]
        edge_rows.append({
            "id": e["id"], "source": e["source"], "target": e["target"],
            "old_extra_requirement": e["extra_requirements"],
            "decision": category, "replacement_condition": replacement,
            "source_url": official[e["source"]]["url"],
            "target_url": official[e["target"]]["url"],
        })
    overlay["s05_edge_count"] = len(edge_rows)
    overlay["s05_edge_review"] = edge_rows
    OUTPUT.write_text(json.dumps(overlay, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# S05 primitive 전제 전수 재검토",
        "",
        "기존 그래프의 S05 목표 조건 **34개 전부**를 SPARTA 원문과 대조했다. 아래의 대체 조건은 TECH별 공격 경로의 **도식적 조건**이며, 괄호 속 OR는 후속 MulVAL 작성 시 별도 `interaction_rule`로 나눈다. R 코드는 기존 그래프의 공통 상태다. `CMD(동작)`은 **감사표의 가지 이름**으로, 같은 대상에 명령을 제출할 경로 `R04`, 명령 DFD 흐름 `S02`, 요소에서 선택한 `func(Unit,Action_by_command)`를 결합한다. 아직 명령 수락·실행을 뜻하지 않는다. 원문 발췌는 각 공식 Description에 포함되는지 검사했다.",
        "",
        "| TECH | 원문 근거 일부 | S05 판정 | 대체 조건 |",
        "| --- | --- | --- | --- |",
    ]
    labels = {
        "previous_valid_command": "기존 유효 명령 결과로 대체",
        "direct_command": "특정 명령/적재 가지에서만 기능 결합",
        "alternative_methods": "명령 외 방법도 있으므로 OR 분리",
        "safe_specific": "Safe 차이가 확인된 가지에서만",
        "actual_design_flaw": "실제 적용 결함 없이는 성공 불가",
    }
    for row in rows:
        lines.append(
            f"| [{row['id']}]({row['url']}) | {row['source_excerpt']} | "
            f"{labels[row['category']]} | `{row['replacement_condition']}` |"
        )
    lines += [
        "",
        "## 연결선에 추가된 S05의 전수 판정",
        "",
        "목표 조건 34건과 별도로 연결선의 추가 조건 **36건**을 확인했다. 폐기된 E126은 다시 살리지 않는다. E235는 침해된 임무 지상 명령 경로 `R11`로 설명한다. E273·E280·E283은 명령 경로만으로 대상 저장값의 수정 가능성을 보일 수 없으므로, 실제 수정 기능과 동일 대상의 쓰기 접근 또는 제어 상태가 없으면 연결을 열지 않는다. 다른 연결선의 명령 가지는 해당 TECH의 다른 OR 방법까지 제한하지 않는다. 특히 E289·E290의 플러딩은 고속 명령 트래픽 자체가 TECH의 행동이며, 일반적인 `commandCallable` 속성을 선행으로 강요하지 않는다.",
        "",
        "| 연결 ID | 앞 → 뒤 TECH | 판정 | 대체 조건 |",
        "| --- | --- | --- | --- |",
    ]
    edge_labels = {
        "removed": "기존 폐기 유지",
        "ground_command_route": "침해 지상 명령 경로",
        "approved_load_or_command": "자격 있는 적재·명령 OR",
        "safe_command_branch": "Safe 명령 가지에만 적용",
        "unproven_command_to_write": "명령 경로만으로 쓰기 불성립",
        "event_command_branch": "이벤트 발생 명령 가지",
        "command_branch_only": "명령 가지에만 적용",
        "command_flood_branch": "명령 플러딩 가지",
        "valid_command_flood_branch": "유효 명령 플러딩 가지",
    }
    for row in edge_rows:
        lines.append(
            f"| {row['id']} | [{row['source']}]({row['source_url']}) → "
            f"[{row['target']}]({row['target_url']}) | {edge_labels[row['decision']]} | "
            f"`{row['replacement_condition']}` |"
        )
    lines += [
        "",
        "## 함께 바꿔야 할 공통 상태",
        "",
        "- `R04`: `R11` 또는 `R12`로 확보한 **명령 제출 경로/기회**다. 명령이 위성에서 수락·실행됐다는 결과가 아니다.",
        "- `R05`: 같은 대상 요소에 대한 명령이 **실제로 수락·실행된 결과**다. `EX-0001.01`, `IA-0007.02`, `IA-0010` 등의 해당 성공 결과 분기가 생산한다. `R04` + DFD 명령 흐름 + `func/2`만으로 자동 도출하지 않는다. `S05`도 일괄 요구하지 않는다.",
        "- `R11`: 침해된 임무 지상 명령 프로세스, 임무별 지상국 관계, 실제 명령 흐름과 접촉을 결합한다. 단순한 지상국 존재는 송신 권한이 아니다.",
        "- `R18`: 도구/악성 입력의 **준비·보유**만 뜻한다. 적용 가능한 결함을 포함하지 않는다.",
        "- `R19`: 알려진 문제에 관한 **지식**만 뜻한다. 실제 빌드가 영향을 받는다는 판단과 분리한다.",
        "",
        "## exploit 가지의 경계",
        "",
        "[REC-0008.03](https://sparta.aerospace.org/technique/REC-0008/03/)은 구성요소·버전을 취약점 자료와 상관시키는 활동이고, [EX-0009.03](https://sparta.aerospace.org/technique/EX-0009/03/)은 실제 빌드와 옵션의 일치를 강조한다. 따라서 초기 exploit 보유 또는 취약점 목록만으로 **대상에서 성공한 침해**를 만들지 않는다. 정확한 대상 빌드/결함이 선행 TECH의 결과로 확인된 경우에만 그 가지를 연다. 설계자가 제품·버전·CVE를 입력하도록 강요하지 않는다. 저장소나 공개 자료에 *정확한 빌드 정보가 포함된 자료*가 있는지만 `software_build_manifest` 데이터 종류로 선택할 수 있다. 읽기·수집·대조는 별도의 TECH 결과다.",
        "",
        "기존 그래프에서 R18을 언급한 시작 TECH **7개**와 목표 조건 **15개**를 각각 확인했다. 시작 TECH의 exploit 경로는 대상에 맞는 결함이 확인된 경우에만 침해 성공으로 이어진다. 같은 TECH의 유효 자격·정상 파일 교환·운영자 상대 입력 경로는 별도 OR다. 목표 조건의 [EX-0009.03](https://sparta.aerospace.org/technique/EX-0009/03/)은 정확한 빌드·결함 일치가 필수다. 나머지 14개는 이미 통제한 요소에 악성 이미지/파일/테이블을 투입하는 **payload 가지**일 수 있어, `R18`을 exploit 성공으로 해석하지 않는다. 준비된 payload와 실제 적재·활성화 결과를 분리한다.",
        "",
        "- R18을 포함한 시작 TECH: " + ", ".join(f"[{tid}]({official[tid]['url']})" for tid in exploit_roots) + ".",
        "- R18을 포함한 목표 조건 중 payload/업데이트 대안: " + ", ".join(f"[{tid}]({official[tid]['url']})" for tid in exploit_targets if tid != "EX-0009.03") + ".",
        "",
        "## C03~C06: 기존 SatVAL 계산과 새 모델의 접점",
        "",
        "이 접점의 실행 코드는 [SPARTA static.P 생성 절차](sparta-static-p-generation.md)에 있다. `tests/fixtures/legacy/sparta_static_demo/static.P`와 증거 JSON은 실제 SatVAL 시나리오로 생성·검증한 예시다. 아래 표의 C05·C06은 자산/노출 입력이 확인된 가지에만 적용된다.",
        "",
        "여기서 ‘생성기’는 시나리오 입력을 계산해 MulVAL 입력 사실을 출력하는 전처리 코드를 뜻한다. 기존 SatVAL은 이미 RF·궤도 접촉 계산과 창 압축을 수행해 `input.P`에 기록한다. 아래의 ‘추가 연결’은 새 DFD와 조건 코드를 그 계산에 맞추는 범위이며, 궤도 계산을 새로 만들라는 뜻이 아니다.",
        "",
        "| 코드 | 기존 SatVAL에서 확인한 것 | 새 모델에 필요한 연결·제한 |",
        "| --- | --- | --- |",
        "| C03 지상 DFD 경로 | DFD의 `flow/3`·`carries/2`와 중간 요소의 `func(Unit,data_forward)`를 검사한다. 궤도 계산 대상이 아니다. | Entry에서 목표까지 같은 내용이 방향대로 전달되면 계산된 Route ID로 `groundPath(Entry,Target,RouteId)`와 `carries(RouteId,DataKind)`를 출력한다. Route의 구성 Flow를 계산 근거에 남긴다. 새 규칙에 `hacl`은 넣지 않는다. |",
        "| C04 지상국 접촉 | [contacts.py](../satval_input_generator/contacts.py)의 `eval_ground_flags`와 [temporal.py](../satval_input_generator/temporal.py)의 창 계산을 재사용한다. | 해당 임무의 DFD Flow ID와 `station_operations` 운용 창에 맞는 지상국 접촉만 `link(Station,Sat,FlowId,rf_frame)`처럼 출력한다. 새 어댑터는 시나리오의 `additional_ground_stations`를 통해 여러 지상국을 반복 계산한다. 운용 창 없이 예비국을 자동 활성화하지 않는다. |",
        "| C05 물리 기회 | [orbit.py](../satval_input_generator/orbit.py)는 궤도 위치·거리·시선, [contacts.py](../satval_input_generator/contacts.py)는 RF 접촉을 계산한다. | `link`와 분리해 `physicalOpportunity(Resource,Target,Kind)`를 쓴다. 공격 자산의 종류·위치·작동 범위, 대상 인터페이스, 시나리오상의 접근·조사 기회를 계산한다. 자산을 **통제하는지**는 시작 가정 또는 RD 결과와 후속 rule에서 결합한다. 실제 조사·도킹·충돌 효과는 TECH 결과다. |",
        "| C06 측면 관측 | [SatVAL 규칙](../SatVAL_rules.P)은 `observesSideChannel`과 `sideChannelByproduct`를 입력받아 `sideChannelObservation`을 도출한다. | `sideChannelObservable(Instrument,Processor,Kind)`은 계측 자산 통제, 실제 노출·측정 경로, 필요한 물리 접근을 결합한 **derived** 상태다. 내부 인증 프로세서의 열·EM 누출은 외부 시선만으로 추정하지 않는다. |",
        "",
        "`link/4`의 세 번째 인자 Reference는 직접 화살표면 DFD Flow ID, 여러 지상 화살표를 지난 경로면 계산된 Route ID다. Route ID는 UI 입력이 아니다. `link`는 **전달 기회**이며 명령 수락·권한·침해가 아니다. 지상국 운용 창은 시나리오 설정에서 확인하고, 광 교차링크 지향 계산이 없는 가지는 `unresolved`로 남긴다. 창 ID는 계산·진단에만 유지한다.",
        "",
        "예를 들어 `flow(f1,user_terminal,gateway)`, `flow(f2,gateway,ground_service)`, 두 Flow의 `carries(...,command)`, `func(gateway,data_forward)`가 성립하면 전처리 결과는 `groundPath(user_terminal,ground_service,route_f1_f2)`와 `carries(route_f1_f2,command)`이다. `route_f1_f2`의 구성 Flow는 계산 근거에 남긴다. RF 직접 접촉은 그린 화살표 ID를 써 `link(ground_station,sat_comms,uplink_1,rf_frame)`로 낸다. 어느 쪽도 공격자 권한을 뜻하지 않는다.",
        "",
        "### C05·C06 출력 기준",
        "",
        "| 가지 | `static.P` 또는 derived로 나오는 조건 | 출력하지 않는 경우 |",
        "| --- | --- | --- |",
        "| C05 시험·디버그 | 시나리오의 시험 접근, 해당 `hasInterface/2`, 물리 장비의 접근 위치가 같은 대상에 결합되면 `physicalOpportunity(...,test_access)` | Pre-Launch 모드만 있고 실제 접근 경로가 없을 때 |",
        "| C05 근접·도킹 | 궤도 자산과 대상의 접근 기하·분석 시점이 맞으면 `physicalOpportunity(...,proximity)`; 도킹 예정·인터페이스까지 맞는 경우에만 별도 `physicalOpportunity(...,docking)` | TLE상 근접만 보이고 도킹 절차·인터페이스가 없을 때는 docking을 출력하지 않음 |",
        "| C05 지향 에너지·운동에너지 | 자산 종류, 궤도·위치, 시선·거리·지향, 그 자산에 설정한 작동 범위를 모두 확인하면 종류별로 `physicalOpportunity(...,laser_exposure)` 또는 `physicalOpportunity(...,intercept)` | 범위나 지향 조건을 모르거나 RF `link`만 있을 때 |",
        "| C06 열·EM·전력 관측 | 계측 장비 통제 AND 시험 계측·근접 관측·명시된 노출 경로 중 하나 AND 같은 대상의 실제 측정 가능성이 확인되면 `sideChannelObservable/3` derived | 내부 프로세서와 보이는 표면·방출 경로의 관계가 확인되지 않았을 때. 키 복원은 관측 이후 TECH 결과 |",
        "",
        "공격 위성 자체의 Type은 `satellite`다. 탑재 계측 장비는 공격자 탭의 `mounted_equipment`로 별도 선택하며 `em_observation_satellite` 같은 결합 Type은 쓰지 않는다. [생성기](../sparta_rules/static_generator.py)는 장비 종류, 위치, 작동 거리, 필요한 지향·인터페이스 정보를 확인해 `physicalOpportunity/3`만 `static.P`에 기록한다. [C06 규칙](../sparta_rules/observation_rules.P)은 장비·플랫폼 통제와 명시된 노출을 결합해 `sideChannelObservable/3`을 derived로 만든다. 알 수 없는 노출을 참으로 추정하지 않는다.",
        "",
        "## UI·시나리오에서 생성할 수 있는 시작 사실",
        "",
        "| 시작 사실 | 실제 입력 위치·출력 기준 |",
        "| --- | --- |",
        "| `func(Unit,Action)` | 해당 스텐실의 기본 기능 또는 그 요소에만 표시되는 동작 선택. 명령 호출 동작은 `data_export_by_command`처럼 Action 코드에서 호출 방식을 구분한다. 중간 전달 요소의 `data_forward`는 실제 전달 기능이 확인될 때만 선택한다. |",
        "| `safeCallable(Unit,Action)` | 해당 요소가 Safe 상태에서도 그 동작을 받을 수 있다고 **알려진 경우만** 요소 속성에서 선택. 평소 불가능하다는 뜻이 아니다. |",
        "| `safeModeFeature(Subject,Feature)` | 해당 명령 처리 요소 또는 명령 Flow의 속성에서 Safe에 **실제로 추가되는** 명령 세트·정비 절차·대체 수신기 또는 확인된 인증 완화를 선택. 위성별 시작 모드는 별도의 `initialMode/2`이며, 하나의 Flow에 확인된 변화를 다른 Flow에 전파하지 않는다. |",
        "| `operatedBy(Payload,Operator)` | 호스티드 탑재체의 운영 주체가 물리 호스트와 다를 때만 기존 자산 그룹 ID를 선택. `componentOf(Payload,HostSat)`는 그대로 물리 소속을 뜻한다. |",
        "| `stores(Store,software_build_manifest,Subject)`·`publiclyAvailable(Subject,software_build_manifest)` | 저장소 데이터 종류 또는 공개 자료 목록에서 **정확한 빌드 정보가 포함된 자료의 존재**만 선택. 제품/버전/CVE 문자열은 입력하지 않으며 실제 확보·결함 일치는 TECH 결과다. |",
        "| `link/4` | DFD의 해당 RF Flow, 공격 장비의 대상 신호 호환, 선택 지상국의 운용, 시간·궤도 접촉을 계산한 경우만 생성. 광 Flow의 지향 계산은 미구현이므로 `unresolved`로 남긴다. |",
        "| `physicalOpportunity/3` | 시나리오의 위치·시선·거리와 필요한 지향/인터페이스/사건 조건을 [생성기](../sparta_rules/static_generator.py)가 검증한 경우만 출력한다. 장비 통제와 실제 효과는 후속 rule이다. |",
        "",
    ]
    REPORT.write_text("\n".join(lines), encoding="utf-8")
    print(f"validated {len(rows)} S05 targets; wrote {OUTPUT.relative_to(ROOT)} and {REPORT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
