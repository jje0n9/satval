from math import isclose

import pytest

from satval_web.priority import review_priority, sampled_coverage
from sparta_rules.static_generator import Facts


def design_graph():
    # Neutral OR alternatives share one input, a third has a different entry.
    nodes = [
        {"id": 1, "kind": "OR", "label": "review goal"},
        {"id": 2, "kind": "AND", "label": "review A", "sparta_id": "IA-0007.02"},
        {"id": 3, "kind": "AND", "label": "review B", "sparta_id": "EX-0012.09"},
        {"id": 4, "kind": "LEAF", "label": "entry", "entry_id": "start"},
        {"id": 5, "kind": "AND", "label": "review C", "sparta_id": "EX-0012.09"},
        {"id": 6, "kind": "LEAF", "label": "other", "entry_id": "other"},
    ]
    pairs = [(1, 2), (1, 3), (1, 5), (2, 4), (3, 4), (5, 6)]
    return {"reachable": True, "goal_id": 1, "nodes": nodes,
            "edges": [{"from": a, "to": b} for a, b in pairs]}


def test_only_complete_proofs_from_selected_entry_are_comparable():
    review = review_priority(design_graph(), Facts(), "IMP-0009", "start")
    assert review["impact"] is None
    assert review["without_entry"] == 1
    assert sorted(p["steps"][0]["weights"]["med"] for p in review["paths"]) == [0.3, 0.7]
    assert all(not p["issues"] for p in review["paths"])


def test_shared_frame_and_signal_evidence_uses_the_frame_coverage_once():
    graph = design_graph()
    facts = Facts()
    times = {"start_utc": "2026-05-14T00:00Z", "end_utc": "2026-05-14T00:04Z", "step_seconds": 60}
    evidence = {"calculation": "satval_contact", "frame_samples_utc": ["2026-05-14T00:00Z"],
                "signal_samples_utc": ["2026-05-14T00:00Z", "2026-05-14T00:01Z"]}
    for i, quality in enumerate(["rf_signal", "rf_frame"], start=7):
        args = ("a", "b", "f", quality)
        facts.add("link", *args, evidence=evidence)
        graph["nodes"].append({"id": i, "kind": "LEAF", "label": "link", "predicate": "link", "arguments": list(args)})
        graph["edges"].append({"from": 2, "to": i})
    review = review_priority(graph, facts, "IMP-0009", "start", times)
    radio = next(p for p in review["paths"] if p["coverage"])
    assert not radio["issues"] and radio["coverage"] == {"covered": 30, "horizon": 240}
    assert isclose(radio["steps"][0]["weights"]["med"] * 30 / 240, .0875)
    assert sampled_coverage(("a", "b", "f", "rf_signal"), facts, times)["covered"] == 90


def test_missing_weight_and_ambiguous_timing_have_no_imputed_score():
    graph = design_graph()
    graph["nodes"][1]["sparta_id"] = "TEST-9999"
    for i in (7, 8):
        graph["nodes"].append({"id": i, "kind": "LEAF", "label": "link", "predicate": "link",
                               "arguments": ["a", "b", "flow" + str(i), "rf_frame"]})
        graph["edges"].append({"from": 2, "to": i})
    row = next(p for p in review_priority(graph, Facts(), "IMP-0009", "start")["paths"] if p["issues"])
    assert row["steps"][0]["weights"] is None and row["coverage"] is None
    assert len(row["issues"]) == 2


@pytest.mark.parametrize("reachable", [True, False])
def test_cyclic_or_unreachable_results_do_not_get_ranks(reachable):
    graph = design_graph()
    graph["reachable"] = reachable
    graph["edges"].append({"from": 2, "to": 1})
    review = review_priority(graph, Facts(), "IMP-0009", "start")
    assert not review["paths"] and review["message"]
