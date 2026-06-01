# SatVAL preprocessing metadata reporting.
from __future__ import annotations

from typing import Any, Optional, List, Dict

from .constants import *
from .models import *
from .utils import *
from .boundary import *
from .evidence import *

def _count_asset_scopes(records: Dict[str, AssetScopeRecord]) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for rec in records.values():
        counts[rec.asset_scope] = counts.get(rec.asset_scope, 0) + 1
    return counts

def _count_boundary_predicates(boundary_records: List[BoundaryFact]) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for rec in boundary_records:
        counts[rec.predicate] = counts.get(rec.predicate, 0) + 1
    return counts

def _count_boundary_source_predicates(boundary_records: List[BoundaryFact]) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for rec in boundary_records:
        counts[rec.predicate] = counts.get(rec.predicate, 0) + len(rec.sources)
    return counts

def _count_witness_types(boundary_witnesses: List[BoundaryWitness]) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for witness in boundary_witnesses:
        counts[witness.witness_type] = counts.get(witness.witness_type, 0) + 1
    return counts

def preprocessing_metadata_report(
    *,
    args: argparse.Namespace,
    sc: Scenario,
    demand_profile: DemandProfile,
    asset_scope_records: Dict[str, AssetScopeRecord],
    asset_scope_warnings: List[str],
    boundary_fact_records: List[BoundaryFact],
    boundary_fact_warnings: List[str],
    boundary_witnesses: List[BoundaryWitness],
    boundary_witness_warnings: List[str],
    boundary_integration: dict,
    boundary_integration_warnings: List[str],
    output_paths: Dict[str, Optional[Path]],
    contact_index_stats: ContactIndexStats,
    run_started_at: datetime,
    run_finished_at: datetime,
    elapsed_sec: float,
) -> dict:
    uses_boundary_assets = any(
        rec.asset_scope == ASSET_SCOPE_BOUNDARY_ONLY
        for rec in asset_scope_records.values()
    )
    completeness = (
        "host_level_all_witness"
        if uses_boundary_assets
        else "complete_concrete"
    )
    warning_groups = {
        "asset_scope": asset_scope_warnings,
        "boundary_facts": boundary_fact_warnings,
        "boundary_witnesses": boundary_witness_warnings,
        "boundary_integration": boundary_integration_warnings,
    }
    all_warnings = [
        {"source": source, "message": message}
        for source, messages in warning_groups.items()
        for message in messages
    ]
    witnessed_boundary_ids = {w.boundary_fact_id for w in boundary_witnesses}
    unwitnessed_boundary_ids = [
        rec.boundary_fact_id for rec in boundary_fact_records
        if rec.boundary_fact_id not in witnessed_boundary_ids
    ]

    return {
        "schema_version": "satval_scalability_preprocessing_v1",
        "generator": {
            "script": Path(__file__).name,
            "generated_at": iso_z(run_finished_at),
            "scenario": str(Path(args.scenario)),
            "static": str(Path(args.static)),
            "rules": str(Path(args.rules)) if args.rules else None,
            "rule_index": str(Path(args.rule_index)) if args.rule_index else None,
            "out": str(Path(args.out)),
            "contact_index": args.contact_index,
            "contact_inference": args.contact_inference,
            "contact_hop_bound": args.contact_hop_bound,
            "contact_source": args.contact_source,
            "contact_target": args.contact_target,
        },
        "scenario": {
            "period": {
                "start": iso_z(sc.time.start),
                "end": iso_z(sc.time.end),
            },
            "step_s": sc.time.step_s,
            "satellite_count": len(sc.sats),
            "normal_satellite_count": len(sc.normal_sats),
            "rogue_satellite_count": len(sc.rogue_sats),
            "has_ground_station": sc.gs is not None,
        },
        "completeness": completeness,
        "abstraction_semantics": {
            "final_graph_node_level": "host_or_satellite",
            "boundary_fact_meaning": "witness_backed_host_level_opportunity",
            "attack_graph_grouping": "none",
            "path_meaning": "concrete_host_path",
            "requires_concretization": False,
            "not_guaranteed": [
                "boundary-only satellites have internal component/service/vulnerability detail",
                "host-level opportunity facts prove component compromise on the relay satellite",
            ] if uses_boundary_assets else [],
        },
        "provenance": {
            "assumption_based": False,
            "assumption_sources": [],
            "link_evidence": "concrete orbital/contact/link computation checked through boundary witnesses",
            "boundary_isl_evidence": (
                "boundary-only relay ISL uses TLE/range/LOS physical contact; "
                "private protocol, auth-domain, and trust-domain metadata are not required"
            ),
            "boundary_abstraction": "boundary-only assets are emitted only as witnessed host-level opportunity facts",
            "host_level_materialization": "all demanded witnessed boundary opportunity facts are emitted as concrete host-level facts",
        },
        "demand_profile": {
            "conservative": demand_profile.conservative,
            "goal_predicates": [p.key for p in demand_profile.goal_predicates],
            "goal_predicate_count": len(demand_profile.goal_predicates),
            "demanded_predicate_count": len(demand_profile.demanded_predicates),
            "demanded_link_predicates": demand_profile.demanded_link_predicates,
            "missing_rule_index_entries": demand_profile.missing_rule_index_entries,
            "missing_rule_index_entry_count": len(demand_profile.missing_rule_index_entries),
        },
        "asset_scope": {
            "counts": _count_asset_scopes(asset_scope_records),
            "asset_count": len(asset_scope_records),
            "detail_file": str(output_paths.get("asset_scope_map")) if output_paths.get("asset_scope_map") else None,
            "warnings_count": len(asset_scope_warnings),
        },
        "boundary_facts": {
            "boundary_fact_count": len(boundary_fact_records),
            "source_fact_count": sum(len(rec.sources) for rec in boundary_fact_records),
            "counts_by_predicate": _count_boundary_predicates(boundary_fact_records),
            "source_counts_by_predicate": _count_boundary_source_predicates(boundary_fact_records),
            "warnings_count": len(boundary_fact_warnings),
        },
        "boundary_witnesses": {
            "witness_count": len(boundary_witnesses),
            "witnessed_boundary_fact_count": len(witnessed_boundary_ids),
            "unwitnessed_boundary_fact_ids": unwitnessed_boundary_ids,
            "counts_by_type": _count_witness_types(boundary_witnesses),
            "warnings_count": len(boundary_witness_warnings),
        },
        "integration_validation": {
            "passes": bool(boundary_integration.get("passes")),
            "host_level_boundary_leak_count": boundary_integration.get("host_level_boundary_leak_count", 0),
            "boundary_detail_leak_count": boundary_integration.get("boundary_detail_leak_count", 0),
            "boundary_opportunity_ref_count": boundary_integration.get("boundary_opportunity_ref_count", 0),
            "unwitnessed_boundary_fact_ids": boundary_integration.get("unwitnessed_boundary_fact_ids", []),
            "unrecorded_boundary_opportunity_facts": boundary_integration.get("unrecorded_boundary_opportunity_facts", []),
            "duplicate_abstract_facts": boundary_integration.get("duplicate_abstract_facts", []),
            "warnings_count": len(boundary_integration_warnings),
        },
        "contact_materialization": contact_index_stats.to_json(),
        "outputs": {
            name: str(path) if path else None
            for name, path in sorted(output_paths.items())
        },
        "warnings": {
            "count": len(all_warnings),
            "by_source": {
                source: len(messages)
                for source, messages in warning_groups.items()
            },
            "items": all_warnings,
        },
        "runtime": {
            "preprocessing_started_at": iso_z(run_started_at),
            "preprocessing_finished_at": iso_z(run_finished_at),
            "preprocessing_elapsed_sec": elapsed_sec,
            "mulval_runtime_sec": None,
            "postprocessing_runtime_sec": None,
        },
    }

__all__ = [name for name in globals() if not name.startswith("__")]
