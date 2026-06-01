import hashlib
import json as _json
import re
from typing import Dict, List, Optional, Set, Tuple

from .graph_summary import _extract_sparta_tag
from .labels import (
    cvss_probability_for_label, get_context_sparta_id,
    is_non_scoring_predicate, is_reportable_sparta_id,
)
from .models import Node
from .phases import (
    PHASE_ORDER, _PREDICATE_ORDER, _is_attack_sequence_node, _phase_for_label,
    _phase_sort_key, attack_sequence_node_ids,
)
from .proof import _proof_scenario_key
from .scoring import _collect_concrete_link_keys

def phase_group_node_ids(path: List[int],
                         nodes: Dict[int, Node]) -> Dict[str, List[int]]:
    """Group visible attack facts into unordered phase buckets.

    MulVAL rules express logical prerequisites, not a total kill-chain order.
    Grouping by phase avoids presenting sibling AND preconditions as if they
    happened sequentially.
    """
    by_label: Dict[str, int] = {}
    for nid in path:
        node = nodes[nid]
        if not _is_attack_sequence_node(node):
            continue
        by_label.setdefault(node.label, nid)

    grouped: Dict[str, List[int]] = {phase: [] for phase in PHASE_ORDER}
    for nid in by_label.values():
        grouped.setdefault(_phase_for_label(nodes[nid].label), []).append(nid)

    return {
        phase: sorted(ids, key=lambda x: _phase_sort_key(x, nodes))
        for phase, ids in grouped.items()
        if ids
    }


def _format_label_with_tag(nid: int,
                           nodes: Dict[int, Node],
                           children: Dict[int, List[int]],
                           path_members: Optional[Set[int]] = None) -> str:
    label = nodes[nid].label
    tag = _extract_sparta_tag(nid, nodes, children, path_members)
    return f"{label} [{tag}]" if tag else label


def phase_groups_for_path(path: List[int],
                          nodes: Dict[int, Node],
                          children: Dict[int, List[int]]) -> List[dict]:
    groups = phase_group_node_ids(path, nodes)
    path_members = set(path)
    out: List[dict] = []
    for phase in PHASE_ORDER:
        ids = groups.get(phase, [])
        if not ids:
            continue
        out.append({
            "phase": phase,
            "node_ids": ids,
            "items": [
                _format_label_with_tag(nid, nodes, children, path_members)
                for nid in ids
            ],
        })
    return out


def summarize_path(path: List[int], nodes: Dict[int, Node],
                   children: Dict[int, List[int]]) -> str:
    """Summarize a proof path as unordered phase groups.

    Filtering is label-based:
      - skip RULE nodes, which describe MulVAL rules
      - skip primitive LEAF facts
      - skip low-level infrastructure facts listed in _SKIP_PREDICATES
      - group remaining facts by semantic phase rather than proof order
    """
    parts: List[str] = []
    for group in phase_groups_for_path(path, nodes, children):
        items = "; ".join(group["items"])
        parts.append(f"[{group['phase']}] {items}")
    return " | ".join(parts) if parts else "(empty_path)"


# ─────────────────────────────────────────────
# Stats
# ─────────────────────────────────────────────

def scenario_key_for_proof(path: List[int],
                           nodes: Dict[int, Node],
                           children: Dict[int, List[int]],
                           goal_id: Optional[int] = None) -> Tuple[Tuple[str, str], ...]:
    """Build the report-level scenario key from scored evidence only."""
    path_members = set(path)
    techniques: Set[str] = set()
    cvss_factors: Set[str] = set()
    goals: Set[str] = set()
    if goal_id is not None and goal_id in nodes:
        goals.add(nodes[goal_id].label)

    for nid in path:
        label = nodes[nid].label
        if _phase_for_label(label) == "Goal":
            goals.add(label)

        cvss = cvss_probability_for_label(label)
        if cvss is not None:
            cvss_factors.add(cvss[0])
            continue

        if is_non_scoring_predicate(label):
            continue

        sid = get_context_sparta_id(nid, nodes, children, path_members)
        if sid and is_reportable_sparta_id(sid):
            techniques.add(sid)

    links = {
        f"{src}|{tgt}|{dir_}|{qual}"
        for src, tgt, dir_, qual in _collect_concrete_link_keys(path, nodes)
    }

    items: List[Tuple[str, str]] = []
    items.extend(("goal", goal) for goal in sorted(goals))
    items.extend(("technique", sid) for sid in sorted(techniques))
    items.extend(("cvss", cve) for cve in sorted(cvss_factors))
    items.extend(("link", link) for link in sorted(links))
    return tuple(items)


def scenario_key_to_strings(key: Tuple[Tuple[str, str], ...]) -> List[str]:
    return [f"{kind}:{value}" for kind, value in key]


_RE_BOUNDARY_FACT_ID = re.compile(r"\bbf_[0-9]{6}\b")


def _normalize_fact_label(text: str) -> str:
    text = str(text).strip()
    if text.endswith("."):
        text = text[:-1]
    return re.sub(r"\s+", "", text)


def path_id_for_nodes(path: List[int]) -> str:
    canonical = _proof_scenario_key(path)
    digest = hashlib.sha1(",".join(str(nid) for nid in canonical).encode("utf-8")).hexdigest()
    return f"path_{digest[:12]}"


def proof_edges_for_scenario(path: List[int],
                             children: Dict[int, List[int]]) -> List[dict]:
    members = set(path)
    return [
        {"from": parent, "to": child}
        for parent in sorted(members)
        for child in children.get(parent, [])
        if child in members
    ]


def _boundary_fact_ids_by_fact_label(boundary_witnesses: Optional[dict]) -> Dict[str, List[str]]:
    out: Dict[str, List[str]] = {}
    if not boundary_witnesses:
        return out
    for witness in boundary_witnesses.get("witnesses", []) or []:
        if not isinstance(witness, dict):
            continue
        bf_id = witness.get("boundary_fact_id")
        if not bf_id:
            continue
        for key in ("source_fact", "abstract_fact", "emitted_fact"):
            fact = witness.get(key)
            if fact:
                label = _normalize_fact_label(str(fact))
                values = out.setdefault(label, [])
                if str(bf_id) not in values:
                    values.append(str(bf_id))
    return out


def boundary_fact_ids_for_path(path: List[int],
                               nodes: Dict[int, Node],
                               fact_label_index: Optional[Dict[str, List[str]]] = None) -> List[str]:
    seen: Set[str] = set()
    out: List[str] = []
    for nid in path:
        label = nodes[nid].label
        for bf_id in _RE_BOUNDARY_FACT_ID.findall(label):
            if bf_id not in seen:
                seen.add(bf_id)
                out.append(bf_id)
        if fact_label_index:
            for bf_id in fact_label_index.get(_normalize_fact_label(label), []):
                if bf_id not in seen:
                    seen.add(bf_id)
                    out.append(bf_id)
    return out


def _node_record(nid: int,
                 nodes: Dict[int, Node],
                 children: Dict[int, List[int]],
                 path_members: Optional[Set[int]] = None) -> dict:
    return {
        "id": nid,
        "label": nodes[nid].label,
        "type": nodes[nid].ntype,
        "is_fact": bool(nodes[nid].is_fact),
        "sparta_id": _extract_sparta_tag(nid, nodes, children, path_members),
    }


def serialize_path_record(rank: int,
                          result: Dict,
                          nodes: Dict[int, Node],
                          children: Dict[int, List[int]],
                          fact_label_index: Optional[Dict[str, List[str]]] = None) -> dict:
    path = list(_proof_scenario_key(result["path"]))
    attack_path = attack_sequence_node_ids(path, nodes)
    grouped_phases = phase_groups_for_path(path, nodes, children)
    proof_edges = proof_edges_for_scenario(path, children)
    path_members = set(path)
    return {
        "path_id": path_id_for_nodes(path),
        "rank": rank,
        "scenario": result["scenario"],
        "env": result["env"],
        "horizon_seconds": float(result["horizon_seconds"]),
        "P_path": result["P_path"],
        "consequence": result["consequence"],
        "risk": result["risk"],
        "temporal_opportunities": result.get("temporal_opportunities", []),
        "scenario_key": scenario_key_to_strings(result["scenario_key"]),
        "node_ids": attack_path,
        "proof_node_ids": path,
        "proof_edges": proof_edges,
        "attack_sequence_node_ids": attack_path,
        "proof_node_count": len(path),
        "proof_edge_count": len(proof_edges),
        "proof_unique_node_count": len(set(path)),
        "proof_repeated_node_count": 0,
        "proof_has_repeated_nodes": False,
        "boundary_fact_ids": boundary_fact_ids_for_path(path, nodes, fact_label_index),
        "phase_groups": grouped_phases,
        "nodes": [_node_record(nid, nodes, children, path_members) for nid in attack_path],
        "proof_nodes": [_node_record(nid, nodes, children, path_members) for nid in path],
        "attack_sequence_nodes": [_node_record(nid, nodes, children, path_members) for nid in attack_path],
    }


def save_paths_json(results: List[Dict],
                    nodes: Dict[int, Node],
                    children: Dict[int, List[int]],
                    out_path: str,
                    *,
                    env: str,
                    horizon_seconds: float,
                    raw_path_count: int,
                    unique_scenario_count: int,
                    top_n: int,
                    max_paths: Optional[int],
                    max_depth: Optional[int],
                    preprocessing_metadata: Optional[dict],
                    boundary_witnesses: Optional[dict] = None) -> None:
    fact_label_index = _boundary_fact_ids_by_fact_label(boundary_witnesses)
    truncated_by_max_paths = max_paths is not None and raw_path_count >= max_paths
    payload = {
        "schema_version": "satval_scalability_paths_v5",
        "mode": "risk-report",
        "enumeration": {
            "unit": "proof_scenario",
            "complete": not truncated_by_max_paths,
            "truncated": truncated_by_max_paths,
            "prune_threshold": None,
            "max_paths": max_paths,
            "max_depth": max_depth,
            "cycle_prevention": "visited node set per recursive proof branch",
            "proof_representation": (
                "OR nodes select one deriving alternative; AND children are an "
                "unordered requirement set. proof_node_ids are canonical sorted "
                "node ids and proof_edges carry the selected dependency DAG."
            ),
            "scenario_deduplication": (
                "report-level key over reportable SPARTA techniques, CVSS "
                "vulnerabilities, concrete temporal links, and goal; generic "
                "derived recon facts stay as evidence, not scenario splitters"
            ),
            "raw_path_count": raw_path_count,
            "raw_proof_scenario_count": raw_path_count,
            "unique_scenario_count": unique_scenario_count,
            "top_n_display_only": top_n,
        },
        "path_views": {
            "phase_groups": "primary report view; unordered facts grouped by semantic phase",
            "node_ids": "alias of attack_sequence_node_ids for compatibility",
            "attack_sequence_node_ids": "label-deduplicated phase-ordered display nodes, not proof of temporal order",
            "proof_node_ids": "canonical sorted node ids in the selected proof scenario",
            "proof_edges": "selected MulVAL dependency edges among proof_node_ids; sibling edges are unordered",
            "temporal_opportunities": (
                "temporal relation factors used for scoring; precedence and "
                "crosslink relations consume their covered linkCapable facts so "
                "sequential windows are not multiplied again as independent exposure"
            ),
        },
        "env": env,
        "horizon_seconds": horizon_seconds,
        "preprocessing": {
            "completeness": preprocessing_metadata.get("completeness") if preprocessing_metadata else None,
            "abstraction_semantics": preprocessing_metadata.get("abstraction_semantics") if preprocessing_metadata else None,
        },
        "paths": [
            serialize_path_record(rank, result, nodes, children, fact_label_index)
            for rank, result in enumerate(results, 1)
        ],
    }
    with open(out_path, "w", encoding="utf-8") as f:
        _json.dump(payload, f, indent=2, ensure_ascii=False)


