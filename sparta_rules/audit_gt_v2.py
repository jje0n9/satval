"""Compare six gt.txt case graphs against typed SPARTA v2 rule dependencies."""
from __future__ import annotations

import json
from collections import Counter, defaultdict, deque
from pathlib import Path

import yaml

from sparta_rules.trace_graph_v2 import atom_parts, compatible, conjuncts

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/01a230a3-292e-7120-9d10-c47b92441870"


def audit():
    text = (ROOT / "paper_artifacts/rq1a_ground_truth/gt.txt").read_text(encoding="utf-8")
    cases = yaml.safe_load(text[text.index("C1-D:"):])
    rules = json.loads((OUT / "satval_v2_rule_catalog.json").read_text(encoding="utf-8"))
    index = json.loads((ROOT / "workspace_data/sparta_audit_2026-11-05/official-index.json").read_text(encoding="utf-8"))
    by_tech, by_head, by_id = defaultdict(list), defaultdict(list), {}
    for rule in rules:
        by_tech[rule["tech"]].append(rule)
        by_head[atom_parts(rule["head"])[0]].append(rule)
        by_id[rule["id"]] = rule
    adjacency = defaultdict(set)
    for target in rules:
        for body in conjuncts(target["body"]):
            for source in by_head[atom_parts(body)[0]]:
                if source["id"] != target["id"] and compatible(source["head"], body):
                    adjacency[source["id"]].add(target["id"])

    def path_between(src, dst):
        queue = deque((rule["id"], [rule["id"]]) for rule in by_tech[src])
        seen = {rule["id"] for rule in by_tech[src]}
        while queue:
            node, path = queue.popleft()
            if len(path) > 1 and by_id[node]["tech"] == dst:
                return path
            for child in adjacency[node]:
                if child not in seen:
                    seen.add(child)
                    queue.append((child, path + [child]))
        return None

    conditional = {
        ("C5", "EX-0002", "DE-0012"):
            "EX-0002의 지오펜스 트리거와 별도로 서로 다른 두 모듈에 오염 패키지가 로드되고 공유 버스가 있어야 DE-0012 조건부 가지가 성립한다.",
        ("C5", "DE-0012", "EXF-0003.02"):
            "DE-0012의 협력 결과와 별도로 침해 모듈에서 송신기까지의 데이터 흐름, 하향링크, 공격자 수신기와 RF 접촉이 있어야 EXF-0003.02 가지가 성립한다.",
    }
    rows = []
    for case_id, case in cases.items():
        for src, dst in case.get("hard_edges") or []:
            deprecated = dst in index and "[DEPRECATED]" in index[dst]["name"]
            path = None if deprecated else path_between(src, dst)
            status = "deprecated_goal" if deprecated else (
                "direct" if path and len(path) == 2 else "indirect" if path else "untraced")
            reason = ("폐기 IMP는 현재 규칙 목표에서 제외했다. 이전 사례의 피해 결과를 현행 IMP로 재분류하려면 실제 변경 상태가 별도로 필요하다."
                      if deprecated else
                      conditional.get((case_id, src, dst),
                      "predicate 경로를 찾았지만 이 사례의 모든 static.P 사실이 동시에 성립하는지는 gt.txt에 없어서 실행 성공으로 판정할 수 없다.")
                      if path else "현재 결과 predicate가 다음 기법의 특정 전제조건을 충족하지 않는다.")
            rows.append({"case": case_id, "source": src, "target": dst,
                         "status": status,
                         "rule_path": path, "and_groups": case.get("and_groups") or [],
                         "case_goal": case.get("goal"), "source_note": case.get("source"),
                         "reason": reason,
                         "source_quote": index.get(src, {}).get("description", "")[:450],
                         "target_quote": index.get(dst, {}).get("description", "")[:450]})
    and_reviews = []
    for case_id, case in cases.items():
        for group in case.get("and_groups") or []:
            targets = {dst for src, dst in case.get("hard_edges") or [] if src in group}
            join_rules = []
            for dst in targets:
                for target_rule in by_tech[dst]:
                    body_atoms = conjuncts(target_rule["body"])
                    if all(any(compatible(source_rule["head"], atom)
                                   for source_rule in by_tech[src] for atom in body_atoms)
                           for src in group):
                        join_rules.append(target_rule["id"])
            and_reviews.append({"case": case_id, "sources": group,
                                "target": ", ".join(sorted(targets)),
                                "join_rules": join_rules,
                                "status": "same_rule_join" if join_rules else "no_same_rule_join"})
    result = {"counts": dict(Counter(row["status"] for row in rows)),
              "cases": list(cases), "edges": rows, "and_reviews": and_reviews}
    (OUT / "gt_v2_audit.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    audit()
