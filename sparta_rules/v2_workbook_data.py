"""Prepare source and coverage rows for the artifact-tool workbook builder."""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from sparta_rules.v2_edge_decisions import REVIEW
from sparta_rules.trace_graph_v2 import atom_parts, conjuncts

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/01a230a3-292e-7120-9d10-c47b92441870"
OFFICIAL = json.loads((ROOT / "workspace_data/sparta_audit_2026-11-05/official-index.json").read_text(encoding="utf-8"))
GRAPH = json.loads((ROOT / "tmp/sparta-xlsx-review-20261202/graph-static-contract-v3.json").read_text(encoding="utf-8"))
RULES = json.loads((OUT / "satval_v2_rule_catalog.json").read_text(encoding="utf-8"))
VERIFY = json.loads((OUT / "v2_verification/verification.json").read_text(encoding="utf-8"))
RULEWISE = json.loads((OUT / "v2_rulewise_verification/verification.json").read_text(encoding="utf-8"))
EDGEWISE = json.loads((OUT / "v2_edge_verification/verification.json").read_text(encoding="utf-8"))
IMP_REACH = json.loads((OUT / "v2_imp_reach.json").read_text(encoding="utf-8"))
IMP_REACH_VERIFY = json.loads((OUT / "v2_imp_reach_verification/verification.json").read_text(encoding="utf-8"))
FINAL_SCOPE = json.loads((OUT / "v2_final_rule_scope.json").read_text(encoding="utf-8"))
PROPERTY_SCHEMA = json.loads((ROOT / "sparta_rules/v2_property_schema.json").read_text(encoding="utf-8"))
TRACE = json.loads((OUT / "v2_graph_trace.json").read_text(encoding="utf-8"))
GT = json.loads((OUT / "gt_v2_audit.json").read_text(encoding="utf-8"))
trace_by_edge = {row["edge"]: row for row in TRACE["rows"]}
scope_by_tech = {row["tech"]: row for row in FINAL_SCOPE["rows"]}
unavailable_rule_ids = {rule_id for model in PROPERTY_SCHEMA["unavailable_models"].values()
                        for rule_id in model["rule_ids"]}

by_tech = defaultdict(list)
for rule in RULES:
    by_tech[rule["tech"]].append(rule)

INPUT_VALUES = {
    "asset": (1, "DFD 자산 유형"), "role": (1, "DFD 요소 역할"),
    "func": (1, "DFD 요소 기능"), "carries": (1, "데이터 흐름 내용"),
    "stores": (1, "저장소 데이터 종류"),
    "flowProtection": (1, "데이터 흐름 보호 항목"),
    "flowKind": (1, "데이터 흐름 유형"),
    "safeCallable": (1, "Safe 허용 기능"),
    "procurementOption": (2, "공격자 자원 획득 가정"),
    "initialControl": (1, "공격자 초기 자원"),
    "serviceRightScope": (2, "공격자 서비스 이용 범위"),
    "toolTargetRole": (1, "공격자 도구 대상"),
    "credentialScope": (2, "공격자 자격 권한"),
    "groundRole": (2, "지상국 임무 역할"),
    "scenarioEvent": (1, "시나리오 이벤트"),
}
base_values, bridge_values = set(), defaultdict(list)
for rule in RULES:
    for atom in conjuncts(rule["body"]):
        pred, args = atom_parts(atom)
        if pred not in INPUT_VALUES:
            continue
        position, _ = INPUT_VALUES[pred]
        value = args[position]
        if value and value[0].islower():
            key = (pred, value)
            if int(rule["id"].split("-")[1]) <= 423:
                base_values.add(key)
            else:
                bridge_values[key].append(rule["id"])
bridge_input_rows = [
    [pred, value, INPUT_VALUES[pred][1], ", ".join(ids[:10]),
     "기존 값 재사용" if (pred, value) in base_values else "새 선택값 확인 필요"]
    for (pred, value), ids in sorted(bridge_values.items())
]


def signature(atom: str) -> str:
    match = re.match(r"(\w+)\((.*)\)", atom)
    if not match:
        return ""
    return match.group(1) + "/" + str(len(match.group(2).split(",")))


rule_rows = []
passed_rule_ids = set(r["id"] for r in RULES) - set(RULEWISE["xsb_missing"])
removed_edge_ids = {e["id"] for e in GRAPH["edges"] if e.get("relation_v3") == "removed_direct_effect"}
passed_edge_ids = ({r["edge"] for r in TRACE["rows"] if r["rule_path"]}
                   - set(EDGEWISE["xsb_missing"]) - removed_edge_ids)
for r in RULES:
    info = OFFICIAL.get(r["tech"], {})
    rule_rows.append([
        r["id"], r["tech"], info.get("name", "Shared state"), r["label"],
        r["body"], r["head"], r["rule"], r["quote"], r["url"],
        r["mapping"], r["confidence"], r["reason"],
        ("XSB 문법 통과. 실제 물리 조건 미생산" if r["id"] in unavailable_rule_ids else
         "개별 XSB 통과. 합성 static.P 증명" if r["id"] in passed_rule_ids else "개별 XSB 미통과"),
    ])

edge_rows = []
relation_counts = Counter()
for edge in GRAPH["edges"]:
    source, target = edge["source"], edge["target"]
    relation = edge.get("relation_v3", "")
    relation_counts[relation] += 1
    path = trace_by_edge[edge["id"]]["rule_path"]
    if relation == "removed_direct_effect":
        status, matched = "기존 그래프에서 제외", ""
        reason = edge.get("decision_reason_v3", "") or "기존 직접 효과 연결을 제외한 행"
    elif path and len(path) == 2:
        status, matched = "직접 규칙 경로", " → ".join(path)
        reason = ("동일한 합성 static.P 사실에서 경로의 각 규칙 본문을 XSB로 증명"
                  if edge["id"] in passed_edge_ids else "경로 XSB 검증 미통과")
    elif path:
        status, matched = "간접 규칙 경로", " → ".join(path)
        reason = ("동일한 합성 static.P 사실에서 중간 단계를 포함한 각 규칙 본문을 XSB로 증명"
                  if edge["id"] in passed_edge_ids else "경로 XSB 검증 미통과")
    else:
        status, matched = "현재 규칙 경로 없음", ""
        reason = REVIEW[edge["id"]][4]
    edge_rows.append([
        edge["id"], source, target, relation, edge.get("causal_grade", ""),
        status, matched, reason, edge.get("source_quote", ""),
        edge.get("target_quote", ""), edge.get("source_url", ""),
        edge.get("target_url", ""),
    ])

graph_ids = {x["source"] for x in GRAPH["edges"]} | {x["target"] for x in GRAPH["edges"]}
imp_reach_rows = []
for row in IMP_REACH["rows"]:
    if row["status"] == "reachable":
        status, reason = "IMP까지 XSB 통과", "같은 합성 static.P에서 각 단계 규칙 본문을 증명"
    else:
        audit = scope_by_tech[row["tech"]]
        status = "부분 비밀 보류" if audit["category"] == "partial_secret" else "IMP 필수 경로 외"
        reason = audit["reason"]
    imp_reach_rows.append([row["tech"], status,
                           " → ".join(row.get("path_techniques", [])),
                           " → ".join(row.get("path", [])),
                           row.get("head", ""), reason])
assert IMP_REACH_VERIFY["xsb_reachable"] == sum(row[1] == "IMP까지 XSB 통과" for row in imp_reach_rows)
tech_rows = []
for tech, info in OFFICIAL.items():
    if "[DEPRECATED]" in info["name"]:
        continue
    ids = [r["id"] for r in by_tech.get(tech, [])]
    if ids:
        status = "규칙 작성"
        reason = (scope_by_tech[tech]["reason"] if tech in scope_by_tech else
                  "이 TECH의 실행 절과 원문 근거를 기록함. 모든 조건부 OR 분기의 실제 위성 성공을 보장하지 않음")
    else:
        status = "규칙 미작성"
        reason = ("기존 자연어 그래프에는 등장하지만 typed 전제와 효과의 실행 규칙을 아직 검증하지 못함"
                  if tech in graph_ids else
                  "기존 자연어 그래프에도 미포함. 원문과 IMP 연결을 다시 검토해야 함")
    tech_rows.append([tech, info["name"], status, len(ids), ", ".join(ids),
                      "예" if tech in graph_ids else "아니오", reason, info["url"]])

direct = sum(row[5] == "직접 규칙 경로" for row in edge_rows)
indirect = sum(row[5] == "간접 규칙 경로" for row in edge_rows)
untraced = sum(row[5] == "현재 규칙 경로 없음" for row in edge_rows)
remaining = {row[0] for row in edge_rows if row[5] == "현재 규칙 경로 없음"}
assert remaining == {"E169", "E172", "E174"}, remaining
assert len(passed_edge_ids) == direct + indirect, (len(passed_edge_ids), direct, indirect)
active_imp = [f"IMP-{i:04d}" for i in range(7, 15)]
imp_covered = [tech for tech in active_imp if tech in by_tech]
data = {
    "summary": [
        ["활성 SPARTA TECH", len(tech_rows)],
        ["작성된 interaction_rule", len(RULES)],
        ["규칙이 있는 TECH", len(by_tech)-1],
        ["활성 IMP 중 규칙이 있는 목표", len(imp_covered)],
        ["자연어 그래프 연결선", len(edge_rows)],
        ["직접 규칙 경로가 있는 선", direct],
        ["간접 규칙 경로가 있는 선", indirect],
        ["현재 규칙 경로가 없는 선", untraced],
        ["개별 XSB 통과 규칙", RULEWISE["xsb_passed"]],
        ["경로별 XSB 통과 연결선", EDGEWISE["xsb_passed"]],
        ["IMP까지 XSB 경로가 확인된 TECH", IMP_REACH_VERIFY["xsb_reachable"]],
        ["IMP 필수 경로 외 또는 부분 비밀 보류 TECH", len(scope_by_tech)],
        ["XSB 사례", VERIFY["case_count"]],
        ["XSB 통과 확인 항목", VERIFY["passed_assertions"]],
    ],
    "rule_rows": rule_rows,
    "tech_rows": tech_rows,
    "edge_rows": edge_rows,
    "imp_reach_rows": imp_reach_rows,
    "gaps": [
        [edge_id, f"{trace_by_edge[edge_id]['source']} → {trace_by_edge[edge_id]['target']}",
         "규칙 경로 있음" if trace_by_edge[edge_id]["rule_path"] else "규칙 경로 없음",
         " → ".join(trace_by_edge[edge_id]["rule_path"] or []),
         status, needed, bridge, static_input, reason,
         next(edge.get("source_quote", "") for edge in GRAPH["edges"] if edge["id"] == edge_id),
         next(edge.get("target_quote", "") for edge in GRAPH["edges"] if edge["id"] == edge_id),
         OFFICIAL[trace_by_edge[edge_id]["source"]]["url"],
         OFFICIAL[trace_by_edge[edge_id]["target"]]["url"]]
        for edge_id, (status, needed, bridge, static_input, reason) in REVIEW.items()
    ],
    "gt_rows": [
        [row["case"], row["source"], row["target"], row["status"],
         " → ".join(row["rule_path"] or []), row["reason"],
         row["source_note"], row["source_quote"], row["target_quote"],
         OFFICIAL.get(row["source"], {}).get("url", ""),
         OFFICIAL.get(row["target"], {}).get("url", "")]
        for row in GT["edges"]
    ],
    "gt_and_rows": [
        [row["case"], " AND ".join(row["sources"]), row["target"],
         ", ".join(row["join_rules"]), row["status"]]
        for row in GT["and_reviews"]
    ],
    "bridge_input_rows": bridge_input_rows,
    "imp_covered": imp_covered,
    "trace_counts": {"direct": direct, "indirect": indirect, "untraced": untraced},
    "verification": VERIFY,
    "rulewise": RULEWISE,
    "edgewise": EDGEWISE,
    "imp_reach_verify": IMP_REACH_VERIFY,
}
(OUT / "satval_v2_workbook_data.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
print(json.dumps({"active_tech":len(tech_rows), "rules":len(RULES),
                  "edge_direct":direct, "edge_indirect":indirect,
                  "edge_untraced":untraced, "edges":len(edge_rows),
                  "imp_with_rule":imp_covered}, ensure_ascii=False))
