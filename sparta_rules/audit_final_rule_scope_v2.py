"""Decide whether each non-IMP-reaching TECH is a missing rule or a terminal state.

This audit deliberately does not add a generic knowledge -> impact bridge.  A
source result can become a prerequisite only when the downstream rule needs
that *same* state; background targeting advice is not an access capability.
"""
from __future__ import annotations

from collections import defaultdict, deque
import json
from pathlib import Path

from sparta_rules.trace_graph_v2 import compatible, conjuncts

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/01a230a3-292e-7120-9d10-c47b92441870"
RULES = OUT / "satval_v2_rule_catalog.json"
REACH = OUT / "v2_imp_reach.json"
OFFICIAL = ROOT / "workspace_data/sparta_audit_2026-11-05/official-index.json"
OUTPUT = OUT / "v2_final_rule_scope.json"


def disposition(tech: str) -> tuple[str, str]:
    if tech in {"EXF-0002.01", "EXF-0002.04"}:
        return ("partial_secret",
                "측정으로 얻은 추론·비트는 사용 가능한 전체 키가 아니다. 키 복구를 확정하는 "
                "양·정렬·검증 조건이 없어 recoveredKey로 승격하지 않는다.")
    if tech == "EXF-0002.03":
        return ("supporting_knowledge",
                "트래픽 패턴에서 얻은 토폴로지·활동 정보는 전체 키, 권한, 명령 사본을 제공하지 않는다.")
    if tech == "REC-0005.04":
        return ("specific_effect_missing",
                "프로브 응답 지식은 EX-0014의 범용 입력 기만 후보로 이어지지만, "
                "특정 기능의 수락·작동 결과가 확인되지 않아 IMP로 승격하지 않는다.")
    if tech == "REC-0005":
        return ("summary_state",
                "통신을 관측했다는 요약 지식은 재전송 가능한 프레임 사본과 다르다. "
                "실제 capturedTraffic·observedDownlink 결과는 세부 규칙에서 소비한다.")
    if tech.startswith("REC-0002"):
        return ("supporting_knowledge",
                "식별자·조직·운용 지식은 표적과 시점을 고르는 데 쓰이지만 "
                "서비스 접근, RF 프레임, 명령 권한을 만들지는 않는다.")
    if tech.startswith("REC-0003"):
        return ("supporting_knowledge",
                "통신 장비·명령 형식·채널 지식은 탐색 범위를 줄이지만 "
                "동일 흐름의 접촉이나 수락되는 명령을 그 자체로 증명하지 않는다.")
    if tech.startswith("REC-0004"):
        return ("supporting_knowledge",
                "발사·FTS 정보는 준비와 타이밍에 도움이 되지만 "
                "발사 서비스 접근이나 우주선 동작 변경을 만들지는 않는다.")
    if tech.startswith("REC-0006"):
        return ("supporting_knowledge",
                "개발·시험 환경 정보는 입력 및 도구 제작을 돕지만 "
                "그 결과만으로 exploit나 배포 경로의 권한이 생기지 않는다.")
    if tech.startswith("REC-0008"):
        return ("supporting_knowledge",
                "공급망·협력기관 정보는 삽입 지점을 찾지만 "
                "그 저장소의 쓰기 권한이나 오염된 패키지 자체는 아니다.")
    if tech == "REC-0009":
        return ("supporting_knowledge",
                "임무 정보는 공격 시점·대상을 고르는 자료이며 "
                "요소 제어 또는 해당 IMP의 직접 상태가 아니다.")
    if tech in {"IA-0001", "IA-0005", "IA-0009"}:
        return ("parent_summary",
                "상위 initialAccess는 여러 세부 접근 방법의 분류 결과다. "
                "후속 규칙은 공급망 오염·도킹·협력기관 등 구체적인 결과를 소비한다.")
    if tech in {"EXF-0002", "EXF-0003"}:
        return ("parent_summary",
                "상위 knowledge 요약은 비밀·명령 사본의 종류와 이용 가능 범위를 보존하지 않는다. "
                "후속 규칙은 세부 sideChannelData·capturedTraffic을 소비한다.")
    if tech == "EX-0012":
        return ("parent_summary",
                "onboard 값 변경 전체를 IMP로 연결하면 어떤 값이 변했는지가 사라진다. "
                "IMP 규칙은 추진·전력·시계 등 구체적인 변경 결과를 소비한다.")
    if tech == "EX-0014":
        return ("parent_summary",
                "범용 spoofedInput만으로는 특정 제어 루프의 작동·Safe 진입을 확정할 수 없다. "
                "영향이 있는 세부 기만 결과는 별도의 후속 규칙에서 소비한다.")
    if tech == "DE-0005":
        return ("concurrent_evasion",
                "Safe 상태의 보호 우회·가시성 저하는 공격의 은폐 또는 수락 조건이다. "
                "그 자체가 IMP는 아니며 구체적인 safeModeAbused 상태는 IMP 규칙에서 소비한다.")
    if tech.startswith("DE-0009"):
        return ("concurrent_evasion",
                "은폐·기만은 감시·귀속을 어렵게 하거나 방어 자원을 소모시킨다. "
                "그 자체로 대상 위성의 IMP를 만들지 않으므로 독립적인 공격 동작과 병행한다.")
    raise AssertionError(f"Unreviewed non-reaching TECH: {tech}")


def excerpt(description: str, tech: str) -> str:
    # One short source fragment per technique; the complete official text is
    # retained in official-index.json and linked by source_url.
    needles = {"EXF-0002.01": "key bits", "EXF-0002.04": "bits of secrets",
               "EXF-0002.03": "topological information", "REC-0005": "capture mission communications",
               "REC-0005.04": "elicit identifiable responses"}
    words = description.replace("\n", " ").split()
    needle = needles.get(tech)
    if needle:
        phrase = needle.split()
        for index in range(len(words) - len(phrase) + 1):
            if " ".join(words[index:index+len(phrase)]).lower().strip(".,") == needle:
                return " ".join(words[max(0, index-7):index+len(phrase)+8])
    return " ".join(words[:19])


def main() -> None:
    rules = json.loads(RULES.read_text(encoding="utf-8"))
    reach = json.loads(REACH.read_text(encoding="utf-8"))
    official = json.loads(OFFICIAL.read_text(encoding="utf-8"))
    by_tech = defaultdict(list)
    for rule in rules:
        by_tech[rule["tech"]].append(rule)
    parents = defaultdict(set)
    for target in rules:
        for atom in conjuncts(target["body"]):
            for source in rules:
                if source["id"] != target["id"] and compatible(source["head"], atom):
                    parents[target["id"]].add(source["id"])
    # Reverse rule dependencies show whether a syntactically compatible path
    # exists before consulting any fixture or the earlier bounded BFS report.
    can_feed_impact = {r["id"] for r in rules if r["tech"].startswith("IMP-")}
    queue = deque(can_feed_impact)
    while queue:
        for source_id in parents[queue.popleft()]:
            if source_id not in can_feed_impact:
                can_feed_impact.add(source_id)
                queue.append(source_id)
    rows = []
    for item in reach["rows"]:
        if item["status"] == "reachable":
            continue
        tech = item["tech"]
        category, reason = disposition(tech)
        own = by_tech[tech]
        assert not any(rule["id"] in can_feed_impact for rule in own), tech
        consumers = sorted({(target["tech"], target["id"], source["id"])
                            for source in own for target in rules if target["id"] != source["id"]
                            for atom in conjuncts(target["body"]) if compatible(source["head"], atom)})
        entry = official[tech]
        decision = {"partial_secret": "block_full_key_inference",
                    "supporting_knowledge": "retain_as_context_not_required_access",
                    "specific_effect_missing": "retain_until_specific_accepted_effect",
                    "summary_state": "use_typed_child_result_instead",
                    "parent_summary": "use_typed_child_result_instead",
                    "concurrent_evasion": "retain_as_optional_parallel_evasion"}[category]
        confidence = "M" if category in {"supporting_knowledge", "concurrent_evasion"} else "H"
        rows.append({"tech": tech, "name": entry["name"], "category": category,
                     "decision": decision, "confidence": confidence, "reason": reason,
                     "rule_ids": [r["id"] for r in own], "direct_results": sorted({r["head"] for r in own}),
                     "compatible_consumers": [{"tech": t, "rule_id": rid, "source_rule": sid}
                                              for t, rid, sid in consumers],
                     "source_excerpt": excerpt(entry["description"], tech),
                     "source_url": entry["url"]})
    assert len(rows) == 36, len(rows)
    assert sum(r["category"] == "partial_secret" for r in rows) == 2
    assert all(r["rule_ids"] for r in rows)
    report = {"total": len(rows), "decision_rule":
              "Only an identical typed result that satisfies a downstream rule is a causal edge; "
              "background knowledge or concealment does not automatically imply IMP.",
              "rows": rows}
    OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Reviewed {len(rows)} non-reaching techniques and wrote {OUTPUT}")


if __name__ == "__main__":
    main()
