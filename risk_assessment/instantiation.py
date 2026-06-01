import json as _json
from typing import Dict, Iterable, List, Optional, Set

from .reporting import _normalize_fact_label, _RE_BOUNDARY_FACT_ID

def _paths_from_report(paths_report: dict) -> List[dict]:
    paths = paths_report.get("paths", [])
    return paths if isinstance(paths, list) else []


def _find_path_record(paths_report: dict, path_id: str) -> Optional[dict]:
    for rec in _paths_from_report(paths_report):
        if isinstance(rec, dict) and rec.get("path_id") == path_id:
            return rec
    return None


def _segment_members(segment_plan: Optional[dict]) -> Dict[str, List[str]]:
    if not segment_plan:
        return {}
    members: Dict[str, List[str]] = {}
    for seg in segment_plan.get("segments", []) or []:
        if not isinstance(seg, dict):
            continue
        seg_id = seg.get("segment_id")
        if not seg_id:
            continue
        members[str(seg_id)] = [str(m) for m in seg.get("members", []) or []]
    return members


def _witnesses_by_boundary_fact(boundary_witnesses: dict) -> Dict[str, List[dict]]:
    out: Dict[str, List[dict]] = {}
    for witness in boundary_witnesses.get("witnesses", []) or []:
        if not isinstance(witness, dict):
            continue
        bf_id = witness.get("boundary_fact_id")
        if bf_id:
            out.setdefault(str(bf_id), []).append(witness)
    return out


def _witnesses_by_fact_label(boundary_witnesses: dict) -> Dict[str, List[dict]]:
    out: Dict[str, List[dict]] = {}
    for witness in boundary_witnesses.get("witnesses", []) or []:
        if not isinstance(witness, dict):
            continue
        for key in ("source_fact", "abstract_fact", "emitted_fact"):
            fact = witness.get(key)
            if fact:
                out.setdefault(_normalize_fact_label(str(fact)), []).append(witness)
    return out


def _boundary_fact_ids_from_path(path_record: dict) -> List[str]:
    seen: Set[str] = set()
    out: List[str] = []
    for bf_id in path_record.get("boundary_fact_ids", []) or []:
        if bf_id and bf_id not in seen:
            seen.add(str(bf_id))
            out.append(str(bf_id))
    for node in _iter_path_record_nodes(path_record):
        for bf_id in _RE_BOUNDARY_FACT_ID.findall(str(node.get("label", ""))):
            if bf_id not in seen:
                seen.add(bf_id)
                out.append(bf_id)
    return out


def _iter_path_record_nodes(path_record: dict) -> Iterable[dict]:
    for key in ("proof_nodes", "nodes", "attack_sequence_nodes"):
        for node in path_record.get(key, []) or []:
            if isinstance(node, dict):
                yield node


def _source_fact_witnesses_from_path(path_record: dict,
                                     source_index: Dict[str, List[dict]]) -> List[dict]:
    seen_witnesses: Set[str] = set()
    out: List[dict] = []
    for node in _iter_path_record_nodes(path_record):
        label = str(node.get("label", ""))
        for witness in source_index.get(_normalize_fact_label(label), []):
            witness_id = str(witness.get("witness_id", ""))
            if witness_id and witness_id in seen_witnesses:
                continue
            if witness_id:
                seen_witnesses.add(witness_id)
            out.append(witness)
    return out


def _candidate_from_witness(witness: dict,
                            segment_members: Dict[str, List[str]]) -> dict:
    segments = [str(s) for s in witness.get("boundary_segments", []) or []]
    assets = [str(a) for a in witness.get("boundary_assets", []) or []]
    assignments: Dict[str, str] = {}
    unresolved_segments: List[str] = []

    if len(segments) == 1 and len(assets) == 1:
        assignments[segments[0]] = assets[0]
    else:
        unresolved_segments = segments

    membership_warnings: List[str] = []
    for seg_id, asset_id in assignments.items():
        members = segment_members.get(seg_id)
        if members is not None and asset_id not in members:
            membership_warnings.append(
                f"{asset_id} is not listed as a member of {seg_id}"
            )

    return {
        "witness_id": witness.get("witness_id"),
        "boundary_fact_id": witness.get("boundary_fact_id"),
        "source_fact": witness.get("source_fact"),
        "abstract_fact": witness.get("abstract_fact"),
        "boundary_assets": assets,
        "boundary_segments": segments,
        "assignments": assignments,
        "unresolved_segments": unresolved_segments,
        "membership_warnings": membership_warnings,
        "evidence": witness.get("evidence", {}),
    }


def _merge_assignments(base: Dict[str, str],
                       addition: Dict[str, str]) -> Optional[Dict[str, str]]:
    merged = dict(base)
    for seg_id, asset_id in addition.items():
        existing = merged.get(seg_id)
        if existing is not None and existing != asset_id:
            return None
        merged[seg_id] = asset_id
    return merged


def instantiate_path(
    *,
    paths_report: dict,
    path_id: str,
    boundary_witnesses: dict,
    segment_plan: Optional[dict],
    limit: int,
) -> dict:
    path_record = _find_path_record(paths_report, path_id)
    if path_record is None:
        raise ValueError(f"path_id not found in paths report: {path_id}")

    boundary_fact_ids = _boundary_fact_ids_from_path(path_record)
    segment_members = _segment_members(segment_plan)
    witness_index = _witnesses_by_boundary_fact(boundary_witnesses)
    source_witness_index = _witnesses_by_fact_label(boundary_witnesses)
    source_fact_witnesses = _source_fact_witnesses_from_path(path_record, source_witness_index)
    missing_witness_ids = [
        bf_id for bf_id in boundary_fact_ids
        if not witness_index.get(bf_id)
    ]

    candidates_by_bf: Dict[str, List[dict]] = {}
    for bf_id in boundary_fact_ids:
        candidates_by_bf[bf_id] = [
            _candidate_from_witness(witness, segment_members)
            for witness in witness_index.get(bf_id, [])
        ]

    if not boundary_fact_ids and source_fact_witnesses:
        selected = [
            _candidate_from_witness(witness, segment_members)
            for witness in source_fact_witnesses
        ]
        boundary_fact_ids = []
        for candidate in selected:
            bf_id = candidate.get("boundary_fact_id")
            if bf_id and bf_id not in boundary_fact_ids:
                boundary_fact_ids.append(str(bf_id))
        return {
            "schema_version": "satval_scalability_instantiated_path_v1",
            "path_id": path_id,
            "status": "concrete",
            "reason": "host-level path already contains witness-backed boundary source facts",
            "abstract_path": path_record,
            "boundary_fact_ids": boundary_fact_ids,
            "assignments": {},
            "solutions": [{
                "assignments": {},
                "unresolved_segments": [],
                "membership_warnings": [
                    warning
                    for candidate in selected
                    for warning in candidate.get("membership_warnings", [])
                ],
                "concrete_steps": [candidate["source_fact"] for candidate in selected],
                "selected_witnesses": selected[:limit],
            }],
            "solution_count_returned": 1,
            "candidate_summary": {
                candidate["boundary_fact_id"]: {
                    "candidate_count": 1,
                    "candidates": [candidate],
                }
                for candidate in selected[:limit]
            },
            "limit": limit,
            "segment_members": {
                seg_id: segment_members.get(seg_id, [])
                for seg_id in sorted({
                    seg
                    for candidate in selected
                    for seg in candidate["boundary_segments"]
                })
            },
        }

    if not boundary_fact_ids:
        return {
            "schema_version": "satval_scalability_instantiated_path_v1",
            "path_id": path_id,
            "status": "concrete",
            "reason": "selected path has no boundary fact ids",
            "abstract_path": path_record,
            "boundary_fact_ids": [],
            "assignments": {},
            "solutions": [],
            "solution_count_returned": 0,
            "candidate_summary": {},
            "limit": limit,
        }

    partial_solutions: List[dict] = []

    def rec(index: int,
            assignments: Dict[str, str],
            selected: List[dict],
            unresolved: List[str],
            membership_warnings: List[str]) -> None:
        if len(partial_solutions) >= limit:
            return
        if index >= len(boundary_fact_ids):
            partial_solutions.append({
                "assignments": dict(assignments),
                "unresolved_segments": sorted(set(unresolved)),
                "membership_warnings": membership_warnings,
                "concrete_steps": [cand["source_fact"] for cand in selected],
                "selected_witnesses": selected,
            })
            return
        bf_id = boundary_fact_ids[index]
        for candidate in candidates_by_bf.get(bf_id, []):
            merged = _merge_assignments(assignments, candidate["assignments"])
            if merged is None:
                continue
            rec(
                index + 1,
                merged,
                selected + [candidate],
                unresolved + candidate["unresolved_segments"],
                membership_warnings + candidate["membership_warnings"],
            )

    if not missing_witness_ids:
        rec(0, {}, [], [], [])

    if missing_witness_ids:
        status = "abstract_only"
        reason = "one or more boundary facts have no witness candidates"
    elif not partial_solutions:
        status = "spurious_abstract_path"
        reason = "witness candidates exist, but no consistent segment-to-asset assignment was found"
    elif any(sol["unresolved_segments"] for sol in partial_solutions):
        status = "partial"
        reason = "witnesses exist, but at least one segment occurrence could not be reduced to a single segment-to-asset assignment"
    else:
        status = "concrete"
        reason = "found at least one consistent concrete witness assignment"

    return {
        "schema_version": "satval_scalability_instantiated_path_v1",
        "path_id": path_id,
        "status": status,
        "reason": reason,
        "abstract_path": path_record,
        "boundary_fact_ids": boundary_fact_ids,
        "missing_witness_boundary_fact_ids": missing_witness_ids,
        "candidate_summary": {
            bf_id: {
                "candidate_count": len(candidates_by_bf.get(bf_id, [])),
                "candidates": candidates_by_bf.get(bf_id, [])[:limit],
            }
            for bf_id in boundary_fact_ids
        },
        "assignments": partial_solutions[0]["assignments"] if partial_solutions else {},
        "solutions": partial_solutions[:limit],
        "solution_count_returned": len(partial_solutions[:limit]),
        "limit": limit,
        "segment_members": {
            seg_id: segment_members.get(seg_id, [])
            for seg_id in sorted({
                seg
                for candidates in candidates_by_bf.values()
                for cand in candidates
                for seg in cand["boundary_segments"]
            })
        },
    }


def save_instantiated_path(report: dict, out_path: str) -> None:
    with open(out_path, "w", encoding="utf-8") as f:
        _json.dump(report, f, indent=2, ensure_ascii=False)


