import re
from typing import Dict, List, Optional, Set, Tuple

from .labels import (
    cvss_probability_for_label, get_context_sparta_id, get_fact_name,
    get_link_endpoints, get_required_link_condition, is_attack_node,
    is_non_scoring_predicate, is_reportable_sparta_id, is_static_fact,
    nrs_impact, nrs_likelihood, parse_label_args,
)
from .models import LinkKey, LinkReq, LinkTimeInfo, Node, TimeAnalysis
from .phases import _impact_sort_key

def _collect_concrete_link_keys(path: List[int],
                                nodes: Dict[int, Node]) -> Set[LinkKey]:
    """Return concrete linkCapable/linkCapableAt requirements in a path."""
    keys: Set[LinkKey] = set()
    for nid in path:
        label = nodes[nid].label
        if label.startswith("linkCapable(") or label.startswith("linkCapableAt("):
            args = parse_label_args(label)
            if len(args) >= 4:
                keys.add((args[0], args[1], args[2], args[3]))
    return keys


def _has_exact_link_time(link_key: LinkKey,
                         time_analysis: TimeAnalysis) -> bool:
    frm, to, dir_, qual = link_key
    return any(
        lk.from_ == frm and lk.to == to and lk.dir_ == dir_ and lk.qual == qual
        for lk in time_analysis.links
    )


def _link_visibility_for_key(link_key: LinkKey,
                             time_analysis: TimeAnalysis) -> float:
    if time_analysis.assume_all_visible:
        return 1.0
    horizon = time_analysis.horizon_seconds
    if horizon <= 0:
        return 0.0

    frm, to, dir_, qual = link_key
    total_dur = 0.0
    for lk in time_analysis.links:
        if lk.from_ == frm and lk.to == to and lk.dir_ == dir_ and lk.qual == qual:
            total_dur += lk.total_duration_sec

    if total_dur <= 0:
        return 1.0
    return min(1.0, total_dur / horizon)


def _visibility_for_dir_qual(req: LinkReq,
                             time_analysis: TimeAnalysis) -> float:
    if time_analysis.assume_all_visible:
        return 1.0
    horizon = time_analysis.horizon_seconds
    if horizon <= 0:
        return 0.0

    req_dir, req_qual = req
    total_dur = 0.0
    for lk in time_analysis.links:
        if lk.dir_ == req_dir and lk.qual == req_qual:
            total_dur += lk.total_duration_sec

    if total_dur <= 0:
        return 1.0
    return min(1.0, total_dur / horizon)


def _compact_label(label: str) -> str:
    return re.sub(r"\s+", "", str(label).strip().rstrip("."))


def _link_label_for_key(link_key: LinkKey) -> str:
    frm, to, dir_, qual = link_key
    return f"linkCapable({frm},{to},{dir_},{qual})"


def _parse_link_capable_key(label: str) -> Optional[LinkKey]:
    compact = _compact_label(label)
    if not (compact.startswith("linkCapable(") or compact.startswith("linkCapableAt(")):
        return None
    args = parse_label_args(compact)
    if len(args) < 4:
        return None
    return (args[0], args[1], args[2], args[3])


def _link_info_for_key(link_key: LinkKey,
                       time_analysis: TimeAnalysis) -> Optional[LinkTimeInfo]:
    frm, to, dir_, qual = link_key
    for lk in time_analysis.links:
        if lk.from_ == frm and lk.to == to and lk.dir_ == dir_ and lk.qual == qual:
            return lk
    return None


def _duration_for_passes(link_key: LinkKey,
                         pass_numbers: Set[int],
                         time_analysis: TimeAnalysis) -> float:
    lk = _link_info_for_key(link_key, time_analysis)
    if lk is None:
        return 0.0
    total = 0.0
    for pass_no in sorted(pass_numbers):
        idx = pass_no - 1
        if 0 <= idx < len(lk.windows):
            total += lk.windows[idx].duration_seconds()
    return total


def _multi_pass_record(first_key: LinkKey,
                       second_key: LinkKey,
                       time_analysis: TimeAnalysis) -> Optional[dict]:
    first_label = _link_label_for_key(first_key)
    second_label = _link_label_for_key(second_key)
    for record in time_analysis.multi_pass:
        if not isinstance(record, dict):
            continue
        if _compact_label(record.get("link_a", "")) != first_label:
            continue
        if _compact_label(record.get("link_b", "")) != second_label:
            continue
        return record
    return None


def _safe_factor(duration_sec: float, time_analysis: TimeAnalysis) -> float:
    if time_analysis.assume_all_visible:
        return 1.0
    horizon = time_analysis.horizon_seconds
    if horizon <= 0:
        return 0.0
    return min(1.0, max(0.0, duration_sec) / horizon)


def _link_precedes_opportunity(first_key: LinkKey,
                               second_key: LinkKey,
                               time_analysis: TimeAnalysis,
                               relation_label: str) -> Optional[dict]:
    if time_analysis.assume_all_visible:
        return {
            "relation": relation_label,
            "kind": "precedence",
            "factor": 1.0,
            "duration_sec": time_analysis.horizon_seconds,
            "valid_first_passes": [],
            "valid_chain_count": None,
            "shortest_gap_sec": None,
            "consumed_links": [_link_label_for_key(first_key), _link_label_for_key(second_key)],
        }

    record = _multi_pass_record(first_key, second_key, time_analysis)
    if record is None:
        return None

    valid_first_passes: Set[int] = set()
    for chain in record.get("chains", []) or []:
        try:
            valid_first_passes.add(int(chain["link_a_pass"]))
        except (KeyError, TypeError, ValueError):
            continue

    if valid_first_passes:
        duration_sec = _duration_for_passes(first_key, valid_first_passes, time_analysis)
    else:
        lk = _link_info_for_key(first_key, time_analysis)
        duration_sec = lk.total_duration_sec if lk else 0.0

    return {
        "relation": relation_label,
        "kind": "precedence",
        "factor": _safe_factor(duration_sec, time_analysis),
        "duration_sec": duration_sec,
        "valid_first_passes": sorted(valid_first_passes),
        "valid_chain_count": record.get("total_chains"),
        "shortest_gap_sec": record.get("shortest_gap_sec"),
        "consumed_links": [_link_label_for_key(first_key), _link_label_for_key(second_key)],
    }


def _temporal_crosslink_opportunity(label: str,
                                    time_analysis: TimeAnalysis) -> Optional[dict]:
    args = parse_label_args(_compact_label(label))
    if len(args) < 3:
        return None
    src, relay, target = args[:3]
    first_key = (src, relay, "uplink", "frame")
    second_key = (relay, target, "isl", "frame")

    detail = _link_precedes_opportunity(first_key, second_key, time_analysis, label)
    if detail is not None:
        detail["kind"] = "temporal_crosslink"
        return detail

    for step in time_analysis.temporal_crosslink_steps:
        if not isinstance(step, dict):
            continue
        if (
            step.get("source") == src
            and step.get("relay_satellite") == relay
            and step.get("target_satellite") == target
        ):
            factor = _link_visibility_for_key(first_key, time_analysis)
            lk = _link_info_for_key(first_key, time_analysis)
            return {
                "relation": label,
                "kind": "temporal_crosslink",
                "factor": factor,
                "duration_sec": lk.total_duration_sec if lk else 0.0,
                "valid_first_passes": [],
                "valid_chain_count": 1,
                "shortest_gap_sec": None,
                "consumed_links": [_link_label_for_key(first_key), _link_label_for_key(second_key)],
            }
    return None


def _link_precedes_opportunity_for_label(label: str,
                                         time_analysis: TimeAnalysis) -> Optional[dict]:
    args = parse_label_args(_compact_label(label))
    if len(args) < 8:
        return None
    first_key = (args[0], args[1], args[2], args[3])
    second_key = (args[4], args[5], args[6], args[7])
    return _link_precedes_opportunity(first_key, second_key, time_analysis, label)


def _gs_overlap_opportunity(label: str,
                            time_analysis: TimeAnalysis) -> Optional[dict]:
    args = parse_label_args(_compact_label(label))
    if len(args) < 3:
        return None
    src, gs, sat = args[:3]
    overlap_duration = 0.0
    overlap_count = 0
    for item in time_analysis.gs_uplink_overlap_opportunities:
        if not isinstance(item, dict):
            continue
        if (
            item.get("source") == src
            and item.get("ground_station") == gs
            and item.get("satellite") == sat
        ):
            overlap_count += 1
            try:
                overlap_duration += float(item.get("overlap_duration_sec", 0.0))
            except (TypeError, ValueError):
                pass
    if overlap_count <= 0:
        return None

    first_key = (src, sat, "uplink", "frame")
    second_key = (gs, sat, "uplink", "frame")
    return {
        "relation": label,
        "kind": "overlap",
        "factor": _safe_factor(overlap_duration, time_analysis),
        "duration_sec": overlap_duration,
        "overlap_count": overlap_count,
        "consumed_links": [_link_label_for_key(first_key), _link_label_for_key(second_key)],
    }


def _temporal_relation_opportunities(path: List[int],
                                     nodes: Dict[int, Node],
                                     time_analysis: TimeAnalysis) -> Tuple[List[dict], Set[LinkKey]]:
    details: List[dict] = []
    consumed_links: Set[LinkKey] = set()
    seen_relations: Set[str] = set()

    for nid in path:
        label = nodes[nid].label
        compact = _compact_label(label)
        if compact in seen_relations:
            continue

        detail: Optional[dict] = None
        if compact.startswith("temporalCrosslinkStep("):
            detail = _temporal_crosslink_opportunity(label, time_analysis)
        elif compact.startswith("linkPrecedes("):
            detail = _link_precedes_opportunity_for_label(label, time_analysis)
        elif compact.startswith("gsUplinkOverlapOpportunity("):
            detail = _gs_overlap_opportunity(label, time_analysis)

        if detail is None:
            continue

        seen_relations.add(compact)
        consumed_for_detail: Set[LinkKey] = set()
        for consumed_label in detail.get("consumed_links", []) or []:
            key = _parse_link_capable_key(consumed_label)
            if key is not None:
                consumed_for_detail.add(key)
        consumed_links.update(consumed_for_detail)
        detail["consumed_links"] = [
            _link_label_for_key(key) for key in sorted(consumed_for_detail)
        ]
        details.append(detail)

    return details, consumed_links


def _add_temporal_requirement(
    *,
    label: str,
    req: LinkReq,
    concrete_link_keys: Set[LinkKey],
    temporal_link_keys: Set[LinkKey],
    broad_temporal_reqs: Set[LinkReq],
    time_analysis: TimeAnalysis,
) -> None:
    """Record one temporal requirement without double-counting concrete links."""
    req_dir, req_qual = req
    concrete_candidates = {
        key for key in concrete_link_keys
        if key[2] == req_dir and key[3] == req_qual
    }
    if concrete_candidates:
        temporal_link_keys.update(concrete_candidates)
        return

    fact_name = get_fact_name(label) or ""
    src, tgt = get_link_endpoints(label, fact_name)
    if src is not None and tgt is not None:
        link_key = (src, tgt, req_dir, req_qual)
        if link_key in concrete_link_keys or _has_exact_link_time(link_key, time_analysis):
            temporal_link_keys.add(link_key)
            return

    broad_temporal_reqs.add(req)


def compute_path_probability(
    path: List[int],
    nodes: Dict[int, Node],
    children: Dict[int, List[int]],
    nrs: Dict[str, Dict[str, int]],
    env: str,
    time_analysis: TimeAnalysis,
    temporal_breakdown: Optional[List[dict]] = None,
) -> float:
    """
    P(proof) = product of scored attack nodes in the proof scenario.
    """
    p = 1.0
    seen_attack_key: Set[Tuple[str, str]] = set()
    concrete_link_keys = _collect_concrete_link_keys(path, nodes)
    temporal_link_keys: Set[LinkKey] = set(concrete_link_keys)
    broad_temporal_reqs: Set[LinkReq] = set()
    path_members = set(path)

    for nid in path:
        node  = nodes[nid]
        label = node.label

        if label.startswith("linkCapable(") or label.startswith("linkCapableAt("):
            continue

        # vulExists: CVSS probability
        cvss = cvss_probability_for_label(label)
        if cvss is not None:
            cve, prob = cvss
            if ("cvss", cve) not in seen_attack_key:
                seen_attack_key.add(("cvss", cve))
                p *= prob
            continue
        if label.startswith("vulExists("):
            continue

        # Static facts: 1.0
        if is_static_fact(label):
            continue

        if is_non_scoring_predicate(label):
            continue

        # Attack node (Fix [1]: by label, not ntype)
        context_sid = get_context_sparta_id(nid, nodes, children, path_members)
        if is_attack_node(label) or context_sid:
            if context_sid and not is_reportable_sparta_id(context_sid):
                continue

            attack_key = ("sparta", context_sid) if context_sid else ("label", label)
            if attack_key in seen_attack_key:
                continue
            seen_attack_key.add(attack_key)

            L_i = nrs_likelihood(context_sid, env, nrs) if context_sid else 1.0

            req = get_required_link_condition(label)
            if req is not None:
                _add_temporal_requirement(
                    label=label,
                    req=req,
                    concrete_link_keys=concrete_link_keys,
                    temporal_link_keys=temporal_link_keys,
                    broad_temporal_reqs=broad_temporal_reqs,
                    time_analysis=time_analysis,
                )

            p *= L_i
            continue

        # RULE / AND / structural nodes: skip

    relation_details, consumed_link_keys = _temporal_relation_opportunities(
        path, nodes, time_analysis
    )
    if temporal_breakdown is not None:
        temporal_breakdown.extend(relation_details)

    consumed_reqs = {(key[2], key[3]) for key in consumed_link_keys}
    for detail in relation_details:
        p *= float(detail.get("factor", 1.0))

    temporal_link_keys.difference_update(consumed_link_keys)

    for link_key in sorted(temporal_link_keys):
        p *= _link_visibility_for_key(link_key, time_analysis)

    for req in sorted(broad_temporal_reqs):
        if req in consumed_reqs:
            continue
        if any(key[2] == req[0] and key[3] == req[1] for key in temporal_link_keys):
            continue
        p *= _visibility_for_dir_qual(req, time_analysis)

    return float(p)


# ─────────────────────────────────────────────
# Consequence
# Fix [6]: --goal-impact CLI arg takes priority
#          fallback: latest phase-ranked NRS_I in the proof scenario
# ─────────────────────────────────────────────

def compute_consequence(
    path: List[int],
    nodes: Dict[int, Node],
    children: Dict[int, List[int]],
    nrs: Dict[str, Dict[str, int]],
    env: str,
    goal_impact: Optional[float],
) -> float:
    """
    Fix [6]:
      If --goal-impact is provided, use it directly (explicit goal-level impact).
      Otherwise, use the latest phase-ranked scored node, so unordered AND
      sibling order cannot change consequence.
    """
    if goal_impact is not None:
        return float(goal_impact)

    path_members = set(path)
    for nid in sorted(path, key=lambda x: _impact_sort_key(x, nodes), reverse=True):
        if is_non_scoring_predicate(nodes[nid].label):
            continue
        sid = get_context_sparta_id(nid, nodes, children, path_members)
        if sid and is_reportable_sparta_id(sid):
            c = nrs_impact(sid, env, nrs)
            if c is not None:
                return float(c)
    return 1.0  # default if nothing found


# ─────────────────────────────────────────────
