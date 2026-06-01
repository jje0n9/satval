import json as _json
import re
from typing import Dict, List, Optional, Set

from .labels import get_context_sparta_id
from .models import Node, TimeAnalysis

def find_goal_node(nodes: Dict[int, Node], goal_regex: str) -> Optional[int]:
    rx = re.compile(goal_regex)
    for vid, node in nodes.items():
        if rx.search(node.label):
            return vid
    return None


# ─────────────────────────────────────────────
# Path summarization
# ─────────────────────────────────────────────

# Predicates to skip even if they are OR/derived nodes
# (too low-level or infrastructure-like to show in scenario summary)
_SKIP_PREDICATES = (
    "linkCapable(", "linkCapableAt(",
    "linkPrecedes(", "linkWindowPrecedes(", "linkWindowOverlaps(", "vulExists(",
    "compLinkCapable(", "compLinkCapableAt(",
    "uplinkAccessWindow(", "gsUplinkOverlapOpportunity(", "temporalCrosslinkStep(", "crosslinkHopCompAt(",
    "relayContact(", "relayReachable(",
    "relayCompromisedNeighbor(", "crosslinkProtocolKnowledge(", "trustedCrosslinkNeighbor(",
    "rfLinkProto(", "rfUplinkCmdProto(",
    "attackerLocated(", "hasRFTransmitter(", "hasRFReceiver(",
    "hasJammer(", "hasSDR(", "hasCryptoCapability(",
    "osintAvailable(", "networkServiceInfo(", "spaceProtocolInfo(",
    "protocolWeakness(", "componentOf(", "hacl(",
    "host(", "attacker(", "satellite(", "groundStation(",
    "compLink(", "connect(", "advances(",
    "resourceReady(",
    "canUseRFTransmitter(", "canUseRFReceiver(",
    "canUseJammer(", "canUseSDR(",
)


# Regex to extract SPARTA ID from RULE labels
# e.g. "RULE 190 (EX 0001 01 Command replay ...)" → "EX-0001.01"
# LEGACY/UNUSED: kept for compatibility with earlier summary code. Current code
# uses _RE_SPARTA_ID_FROM_RULE through _sparta_id_from_rule_label().
_RE_SPARTA_ID = re.compile(r"\(([A-Z]{2,4})\s+(\d{4})\s*(\d{2})?\s")


def _extract_sparta_tag(nid: int,
                        nodes: Dict[int, Node],
                        children: Dict[int, List[int]],
                        path_members: Optional[Set[int]] = None) -> Optional[str]:
    """Extract a SPARTA ID from direct mapping or the selected deriving RULE.

    Example: "RULE 190 (EX 0001 01 ...)" -> "EX-0001.01".
    """
    return get_context_sparta_id(nid, nodes, children, path_members)


def find_goal_nodes(nodes: Dict[int, Node], goal_regex: Optional[str]) -> List[dict]:
    matches: List[dict] = []
    rx = re.compile(goal_regex) if goal_regex else None
    for vid, node in sorted(nodes.items()):
        if rx:
            matched = bool(rx.search(node.label))
        else:
            matched = node.label.startswith("attackGoal")
        if matched:
            matches.append({
                "id": vid,
                "label": node.label,
                "type": node.ntype,
                "is_fact": bool(node.is_fact),
            })
    if not matches and not goal_regex and 1 in nodes:
        node = nodes[1]
        matches.append({
            "id": 1,
            "label": node.label,
            "type": node.ntype,
            "is_fact": bool(node.is_fact),
            "fallback": "vertex_1",
        })
    return matches


def _safe_density(node_count: int, edge_count: int) -> float:
    if node_count <= 1:
        return 0.0
    return edge_count / float(node_count * (node_count - 1))


def _node_type_counts(nodes: Dict[int, Node]) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for node in nodes.values():
        counts[node.ntype] = counts.get(node.ntype, 0) + 1
    return counts


def _segment_plan_summary(segment_plan: Optional[dict]) -> dict:
    if not segment_plan:
        return {
            "provided": False,
            "segment_count": None,
            "detailed_segment_count": None,
            "boundary_only_segment_count": None,
            "boundary_only_member_count": None,
            "boundary_only_members": [],
            "boundary_segment_ids": [],
        }
    counts = segment_plan.get("counts", {}) if isinstance(segment_plan.get("counts"), dict) else {}
    segments = segment_plan.get("segments", []) if isinstance(segment_plan.get("segments"), list) else []
    boundary_segments = [
        seg for seg in segments
        if isinstance(seg, dict) and not bool(seg.get("detailed"))
    ]
    boundary_members: List[str] = []
    boundary_segment_ids: List[str] = []
    for seg in boundary_segments:
        sid = seg.get("segment_id")
        if sid:
            boundary_segment_ids.append(str(sid))
        for member in seg.get("members", []) or []:
            boundary_members.append(str(member))
    return {
        "provided": True,
        "segment_count": counts.get("segments", len(segments)),
        "detailed_segment_count": counts.get("detailed_segments"),
        "boundary_only_segment_count": counts.get("boundary_only_segments", len(boundary_segments)),
        "boundary_only_member_count": len(sorted(set(boundary_members))),
        "boundary_only_members": sorted(set(boundary_members)),
        "boundary_segment_ids": sorted(set(boundary_segment_ids)),
    }


def _boundary_witness_summary(boundary_witnesses: Optional[dict]) -> dict:
    if not boundary_witnesses:
        return {
            "provided": False,
            "witness_count": None,
            "witnessed_boundary_fact_count": None,
            "unwitnessed_boundary_fact_ids": [],
            "counts": {},
        }
    witnesses = boundary_witnesses.get("witnesses", [])
    if not isinstance(witnesses, list):
        witnesses = []
    witnessed_ids = {
        str(w.get("boundary_fact_id"))
        for w in witnesses
        if isinstance(w, dict) and w.get("boundary_fact_id")
    }
    return {
        "provided": True,
        "witness_count": boundary_witnesses.get("witness_count", len(witnesses)),
        "witnessed_boundary_fact_count": boundary_witnesses.get(
            "witnessed_boundary_fact_count",
            len(witnessed_ids),
        ),
        "unwitnessed_boundary_fact_ids": boundary_witnesses.get("unwitnessed_boundary_fact_ids", []),
        "counts": boundary_witnesses.get("counts", {}),
    }


def _boundary_fact_summary(boundary_facts: Optional[dict],
                           preprocessing_metadata: Optional[dict]) -> dict:
    meta_bf = {}
    if preprocessing_metadata and isinstance(preprocessing_metadata.get("boundary_facts"), dict):
        meta_bf = preprocessing_metadata["boundary_facts"]
    if not boundary_facts:
        return {
            "provided": False,
            "boundary_fact_count": meta_bf.get("boundary_fact_count"),
            "source_fact_count": meta_bf.get("source_fact_count"),
            "counts_by_predicate": meta_bf.get("counts_by_predicate", {}),
            "source_counts_by_predicate": meta_bf.get("source_counts_by_predicate", {}),
        }
    return {
        "provided": True,
        "boundary_fact_count": boundary_facts.get("boundary_fact_count"),
        "source_fact_count": boundary_facts.get("source_fact_count"),
        "counts_by_predicate": boundary_facts.get("counts", {}),
        "source_counts_by_predicate": boundary_facts.get("source_fact_counts", {}),
    }


def _atom_appears(label: str, atom: str) -> bool:
    return re.search(rf"(?<![A-Za-z0-9_]){re.escape(atom)}(?![A-Za-z0-9_])", label) is not None


def _materialized_boundary_hosts(nodes: Dict[int, Node],
                                 boundary_members: List[str]) -> List[dict]:
    out: List[dict] = []
    for member in boundary_members:
        hits = [
            {"id": vid, "label": node.label}
            for vid, node in sorted(nodes.items())
            if _atom_appears(node.label, member)
        ]
        if hits:
            out.append({
                "asset_id": member,
                "node_count": len(hits),
                "nodes": hits[:10],
            })
    return out


def build_graph_summary(
    *,
    nodes: Dict[int, Node],
    children: Dict[int, List[int]],
    parents: Dict[int, List[int]],
    goal_regex: Optional[str],
    time_analysis: Optional[TimeAnalysis],
    boundary_facts: Optional[dict],
    boundary_witnesses: Optional[dict],
    segment_plan: Optional[dict],
    preprocessing_metadata: Optional[dict],
) -> dict:
    edge_set = {
        (parent, child)
        for parent, child_list in children.items()
        for child in child_list
    }
    segment_summary = _segment_plan_summary(segment_plan)
    materialized_boundary_hosts = _materialized_boundary_hosts(
        nodes,
        segment_summary["boundary_only_members"],
    )
    boundary_fact_summary = _boundary_fact_summary(boundary_facts, preprocessing_metadata)
    witness_summary = _boundary_witness_summary(boundary_witnesses)
    meta_integration = {}
    if preprocessing_metadata and isinstance(preprocessing_metadata.get("integration_validation"), dict):
        meta_integration = preprocessing_metadata["integration_validation"]

    return {
        "schema_version": "satval_scalability_graph_summary_v1",
        "mode": "graph-summary",
        "enumerated_paths": False,
        "graph": {
            "node_count": len(nodes),
            "edge_count": len(edge_set),
            "density": _safe_density(len(nodes), len(edge_set)),
            "node_type_counts": _node_type_counts(nodes),
            "fact_node_count": sum(1 for node in nodes.values() if node.is_fact),
            "root_candidate_count": sum(1 for vid in nodes if vid not in parents),
            "leaf_candidate_count": sum(1 for vid in nodes if vid not in children),
        },
        "goal_nodes": find_goal_nodes(nodes, goal_regex),
        "time_analysis": {
            "provided": time_analysis is not None,
            "horizon_seconds": time_analysis.horizon_seconds if time_analysis else None,
            "period_start": time_analysis.period_start.isoformat().replace("+00:00", "Z") if time_analysis else None,
            "period_end": time_analysis.period_end.isoformat().replace("+00:00", "Z") if time_analysis else None,
            "link_count": len(time_analysis.links) if time_analysis else None,
            "multi_pass_count": len(time_analysis.multi_pass) if time_analysis else None,
            "temporal_crosslink_step_count": len(time_analysis.temporal_crosslink_steps) if time_analysis else None,
            "gs_uplink_overlap_opportunity_count": len(time_analysis.gs_uplink_overlap_opportunities) if time_analysis else None,
        },
        "segments": segment_summary,
        "boundary_facts": boundary_fact_summary,
        "boundary_witnesses": witness_summary,
        "integration_validation": {
            "provided": bool(meta_integration),
            "passes": meta_integration.get("passes"),
            "host_level_boundary_leak_count": meta_integration.get("host_level_boundary_leak_count"),
            "unwitnessed_boundary_fact_ids": meta_integration.get("unwitnessed_boundary_fact_ids", []),
            "duplicate_abstract_facts": meta_integration.get("duplicate_abstract_facts", []),
        },
        "materialized_external_hosts": {
            "boundary_only_member_count": segment_summary["boundary_only_member_count"],
            "materialized_boundary_only_host_count": len(materialized_boundary_hosts),
            "materialized_boundary_only_hosts": materialized_boundary_hosts,
        },
        "preprocessing": {
            "provided": preprocessing_metadata is not None,
            "completeness": preprocessing_metadata.get("completeness") if preprocessing_metadata else None,
            "abstraction_semantics": preprocessing_metadata.get("abstraction_semantics") if preprocessing_metadata else None,
            "warnings": preprocessing_metadata.get("warnings") if preprocessing_metadata else None,
            "runtime": preprocessing_metadata.get("runtime") if preprocessing_metadata else None,
        },
    }


def write_graph_summary(summary: dict, path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        _json.dump(summary, f, indent=2, ensure_ascii=False)


