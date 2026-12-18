"""Retrospective design-review metrics for completed MulVAL proofs."""
from collections import Counter, defaultdict
from datetime import datetime
from functools import lru_cache
from graphlib import CycleError, TopologicalSorter
from math import prod
from pathlib import Path

from risk_assessment.config import NRS_L_TO_PROB
from risk_assessment.io import load_nrs
from risk_assessment.models import Node, TimeAnalysis, TimeWindow
from risk_assessment.proof import enumerate_proof_scenarios
from risk_assessment.reporting import path_id_for_nodes
from satval_input_generator.temporal import build_intervals


@lru_cache(maxsize=1)
def catalog():
    return load_nrs(str(Path(__file__).resolve().parents[1] / "risk_assessment/data/nrs_scores.csv"))


def proof_sets(graph):
    """Reuse the project proof reader, rejecting partial enumerations as rankings."""
    nodes = {n["id"]: Node(n["label"], n["kind"], int(n["kind"] == "LEAF")) for n in graph["nodes"]}
    children = defaultdict(set)
    for edge in graph["edges"]:
        children[edge["from"]].add(edge["to"])
    root = graph["goal_id"]
    seen, pending = set(), [root]
    while pending:
        current = pending.pop()
        if current not in seen:
            seen.add(current)
            pending.extend(children[current])
    requires = {n: sorted(children[n]) for n in seen}
    try:
        order = list(TopologicalSorter(requires).static_order())
    except CycleError:
        return [], "A cyclic dependency prevents ranking all paths."
    counts, sizes, depths = {}, {}, {}
    for n in order:
        deps = requires[n]
        alternatives = [counts[d] for d in deps]
        counts[n] = max(1, sum(alternatives)) if nodes[n].ntype == "OR" else prod(alternatives)
        sizes[n] = 1 + sum(sizes[d] for d in deps)
        depths[n] = 1 + max((depths[d] for d in deps), default=0)
        if depths[n] > 120 or sizes[n] * counts[n] > 100000:
            return [], "Path combinations exceeded the review limit, so the full ranking was not calculated."
    return enumerate_proof_scenarios(root, nodes, requires, None, 120), None


def sampled_coverage(args, facts, time):
    quality = args[-1].split("_")[-1]
    key = {"signal": "signal_samples_utc", "frame": "frame_samples_utc"}.get(quality)
    if not key or not time:
        return None
    evidence = facts.facts.get(("link", args), [])
    stamps = {dt for source in evidence if source.get("calculation") == "satval_contact"
              for dt in source.get(key, [])}
    if not stamps:
        return None
    start, end = (datetime.fromisoformat(time[k].replace("Z", "+00:00")) for k in ("start_utc", "end_utc"))
    duration = (end - start).total_seconds()
    clock = TimeAnalysis(duration, start, end, [], [], [], [], step_seconds=time["step_seconds"])
    times = sorted(datetime.fromisoformat(s.replace("Z", "+00:00")) for s in stamps)
    windows = [TimeWindow(a, b) for a, b in build_intervals(times, clock.step_seconds)]
    return {"covered": clock.covered_seconds(windows), "horizon": duration}


def review_priority(graph, facts, goal, entry, time=None):
    review = {"paths": [], "message": None, "goal": goal, "impact": catalog().get(goal),
              "without_entry": 0}
    if not graph["reachable"]:
        review["message"] = "No path reached the goal during this analysis period."
        return review
    paths, review["message"] = proof_sets(graph)
    by_id = {n["id"]: n for n in graph["nodes"]}
    coverage_cache = {}
    for path in paths:
        items = [by_id[n] for n in path]
        if not any(n.get("entry_id") == entry and entry is not None for n in items):
            review["without_entry"] += 1
            continue
        # The goal contributes I_goal. Helpers and duplicated prerequisite leaves are structural.
        techniques = Counter(n["sparta_id"] for n in items if n.get("sparta_id") and n["sparta_id"] != goal)
        issues, steps = [], []
        if not techniques:
            issues.append("No preceding technique maps to a likelihood score.")
        for sid, occurrences in sorted(techniques.items()):
            levels = catalog().get(sid)
            if not levels:
                issues.append(sid + " has no NRS likelihood source.")
            if occurrences > 1:
                issues.append(sid + " has multiple rules that may represent the same step.")
            steps.append({"id": sid, "weights": {
                env: NRS_L_TO_PROB[levels[env + "_L"]] for env in ("high", "med", "low")
            } if levels else None})
        links = {tuple(n["arguments"]) for n in items if n.get("predicate") == "link"}
        # A decoded frame on one link subsumes the signal requirement on that very link.
        links = {k for k in links if not (k[-1].endswith("_signal") and
                 (*k[:-1], k[-1].replace("_signal", "_frame")) in links)}
        coverage = None
        if len(links) == 1:
            key, = links
            if key not in coverage_cache:
                coverage_cache[key] = sampled_coverage(key, facts, time)
            coverage = coverage_cache[key]
            if coverage is None:
                issues.append("No contact-duration evidence exists for this link.")
        elif len(links) > 1:
            issues.append("Duration must be validated for how multiple links are used and ordered or overlapped.")
        if any(n.get("predicate") == "physicalOpportunity" for n in items):
            issues.append("Verify the time scope of the physical access opportunity.")
        review["paths"].append({"id": path_id_for_nodes(path), "steps": steps,
                                "coverage": coverage, "issues": issues})
    return review
