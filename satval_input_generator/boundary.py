# SatVAL boundary fact generation.
from __future__ import annotations

import json
from typing import Any, Optional, List, Dict, Tuple

from .constants import *
from .models import *
from .utils import *
from .rules import *
from .temporal import *
from .contacts import *
from .evidence import *

def sanitize_boundary_only_satellites(sc: Scenario,
                                      records: Dict[str, AssetScopeRecord]) -> List[str]:
    """Enforce public-data-only YAML semantics for boundary-only satellites."""
    warnings: List[str] = []
    for sat in sc.sats:
        rec = records.get(sat.id)
        if rec is None or rec.asset_scope != ASSET_SCOPE_BOUNDARY_ONLY:
            continue

        ignored: List[str] = []
        if any(getattr(sat, attr) is not None for attr in SATELLITE_RF_ATTRS):
            ignored.append("rf")
            for attr in SATELLITE_RF_ATTRS:
                setattr(sat, attr, None)

        for attr, label in BOUNDARY_ONLY_IGNORED_ATTRS:
            if getattr(sat, attr) is not None:
                ignored.append(label)
                setattr(sat, attr, None)

        if ignored:
            msg = (
                f"{sat.id} boundary_only public-data-only sanitizer ignored "
                "satellite YAML field(s): " + ", ".join(sorted(set(ignored)))
            )
            rec.warnings.append(msg)
            warnings.append(msg)

    return warnings

def _boundary_fact_id(seq: int) -> str:
    return f"bf_{seq:06d}"

def _boundary_assets_for_args(args: List[str],
                              records: Dict[str, AssetScopeRecord]) -> List[str]:
    return sorted({
        arg for arg in args
        if arg in records and records[arg].asset_scope == ASSET_SCOPE_BOUNDARY_ONLY
    })

def _boundary_predicate_demanded(predicate: str,
                                 demand_profile: DemandProfile) -> bool:
    if demand_profile.conservative:
        return True
    demanded = set(demand_profile.demanded_link_predicates)
    return predicate in demanded

def _demanded_link_predicate_set(demand_profile: DemandProfile) -> set[str]:
    if demand_profile.conservative:
        return {
            "linkCapable",
            "linkPrecedes",
            "temporalCrosslinkStep",
            "gsUplinkOverlapOpportunity",
            "orbitalContact",
        }
    return set(demand_profile.demanded_link_predicates)

def _demand_requires_isl_materialization(demand_profile: DemandProfile,
                                         contact_inference: str = "full") -> bool:
    demanded = _demanded_link_predicate_set(demand_profile)
    # Neutral orbitalContact/2 H-hop experiments need hop-by-hop satellite contact
    # edges.
    if "orbitalContact" in demanded and contact_inference == "goal_directed":
        return True
    return bool(demanded & {
        "linkCapable",
        "linkPrecedes",
        "temporalCrosslinkStep",
    })

def _demand_requires_link_precedes(demand_profile: DemandProfile) -> bool:
    return "linkPrecedes" in _demanded_link_predicate_set(demand_profile)

def _demand_requires_temporal_crosslink(demand_profile: DemandProfile) -> bool:
    return "temporalCrosslinkStep" in _demanded_link_predicate_set(demand_profile)

def _demand_requires_gs_overlap(demand_profile: DemandProfile) -> bool:
    return "gsUplinkOverlapOpportunity" in _demanded_link_predicate_set(demand_profile)

def _demand_is_tle_only_contact_exposure(demand_profile: DemandProfile,
                                         contact_inference: str) -> bool:
    """True for public orbital-contact goals that should emit only orbitalContact/2."""
    if demand_profile.conservative or contact_inference != "goal_directed":
        return False
    demanded = _demanded_link_predicate_set(demand_profile)
    detailed_or_compact = {
        "linkCapable",
        "linkPrecedes",
        "temporalCrosslinkStep",
        "gsUplinkOverlapOpportunity",
    }
    return "orbitalContact" in demanded and not bool(demanded & detailed_or_compact)

def compile_host_gated_boundary_facts(
    facts: List[str],
    records: Dict[str, AssetScopeRecord],
    demand_profile: DemandProfile,
) -> Tuple[List[str], List[BoundaryFact], List[str]]:
    transformed: List[str] = []
    boundary_records: List[BoundaryFact] = []
    record_by_signature: Dict[Tuple[str, str], BoundaryFact] = {}
    warnings: List[str] = []

    def add_boundary(predicate: str,
                     emitted_fact: str,
                     source_fact: str,
                     boundary_assets: List[str],
                     emit_to_input: bool = True) -> None:
        if not _boundary_predicate_demanded(predicate, demand_profile):
            return
        source = BoundarySource(
            source_fact=source_fact,
            boundary_assets=sorted(set(boundary_assets)),
        )
        signature = (predicate, emitted_fact)
        existing = record_by_signature.get(signature)
        if existing:
            existing.sources.append(source)
            return

        bf_id = _boundary_fact_id(len(boundary_records) + 1)
        record = BoundaryFact(
            boundary_fact_id=bf_id,
            predicate=predicate,
            abstract_fact=emitted_fact,
            abstract_signature=emitted_fact,
            sources=[source],
            emitted_to_input=emit_to_input,
        )
        if emit_to_input:
            transformed.append(emitted_fact)
        boundary_records.append(record)
        record_by_signature[signature] = record

    blocked_link_capable_count = 0

    for fact in facts:
        m = _RE_LINK_CAPABLE_FACT.match(fact)
        if m:
            frm, to, direction, quality = m.groups()
            boundary_assets = _boundary_assets_for_args([frm, to], records)
            if not boundary_assets:
                transformed.append(fact)
                continue
            add_boundary("linkCapable", fact, fact, boundary_assets, emit_to_input=False)
            blocked_link_capable_count += 1
            continue

        m = _RE_LINK_PRECEDES_FACT.match(fact)
        if m:
            f1, t1, d1, q1, f2, t2, d2, q2 = m.groups()
            boundary_assets = _boundary_assets_for_args([f1, t1, f2, t2], records)
            if not boundary_assets:
                transformed.append(fact)
                continue
            add_boundary("linkPrecedes", fact, fact, boundary_assets)
            continue

        m = _RE_TEMPORAL_CROSSLINK_STEP_FACT.match(fact)
        if m:
            src, relay, target = m.groups()
            boundary_assets = _boundary_assets_for_args([relay, target], records)
            if not boundary_assets:
                transformed.append(fact)
                continue
            if target in boundary_assets:
                warnings.append(
                    f"Suppressed temporalCrosslinkStep with boundary-only target: {fact}"
                )
            elif relay in boundary_assets:
                warnings.append(
                    f"Suppressed temporalCrosslinkStep with boundary-only relay: {fact}"
                )
            else:
                warnings.append(
                    f"Suppressed temporalCrosslinkStep with boundary-only target: {fact}"
                )
            continue

        m = _RE_GS_UPLINK_OVERLAP_OPPORTUNITY_FACT.match(fact)
        if m:
            src, gs, sat = m.groups()
            boundary_assets = _boundary_assets_for_args([sat], records)
            if not boundary_assets:
                transformed.append(fact)
                continue
            add_boundary("gsUplinkOverlapOpportunity", fact, fact, boundary_assets)
            continue

        transformed.append(fact)

    if blocked_link_capable_count:
        warnings.append(
            f"Blocked {blocked_link_capable_count} linkCapable fact(s) with "
            "boundary_only endpoint(s) from input.P; concrete witness checks "
            "are reflected in preprocessing metadata"
        )

    return transformed, boundary_records, warnings

def _window_index(windows: List[LinkWindowFact]) -> Dict[Tuple[str, str, str, str], List[LinkWindowFact]]:
    index: Dict[Tuple[str, str, str, str], List[LinkWindowFact]] = {}
    for w in windows:
        index.setdefault((w.frm, w.to, w.direction, w.quality), []).append(w)
    for key in index:
        index[key].sort(key=lambda w: (w.start, w.end, w.wid))
    return index

def build_boundary_witnesses(
    boundary_records: List[BoundaryFact],
    window_registry: List[LinkWindowFact],
    temporal_crosslink_data: List[dict],
    gs_uplink_overlap_data: List[dict],
) -> Tuple[List[BoundaryWitness], List[str]]:
    witnesses: List[BoundaryWitness] = []
    warnings: List[str] = []
    win_index = _window_index(window_registry)

    temporal_index = {
        f"temporalCrosslinkStep({d['source']}, {d['relay_satellite']}, {d['target_satellite']}).": d
        for d in temporal_crosslink_data
    }
    gs_overlap_index = {
        f"gsUplinkOverlapOpportunity({d['source']}, {d['ground_station']}, {d['satellite']}).": d
        for d in gs_uplink_overlap_data
    }
    def add_witness(rec: BoundaryFact, witness_type: str) -> None:
        witnesses.append(BoundaryWitness(
            witness_id=f"bw_{len(witnesses) + 1:06d}",
            boundary_fact_id=rec.boundary_fact_id,
            witness_type=witness_type,
        ))

    for rec in boundary_records:
        for source in rec.sources:
            source_fact = source.source_fact
            m = _RE_LINK_CAPABLE_FACT.match(source_fact)
            if m:
                frm, to, direction, quality = m.groups()
                windows = win_index.get((frm, to, direction, quality), [])
                if not windows:
                    warnings.append(f"No window witness found for {rec.boundary_fact_id}: {source_fact}")
                    continue
                add_witness(rec, "link_window")
                continue

            m = _RE_LINK_PRECEDES_FACT.match(source_fact)
            if m:
                f1, t1, d1, q1, f2, t2, d2, q2 = m.groups()
                first_windows = win_index.get((f1, t1, d1, q1), [])
                second_windows = win_index.get((f2, t2, d2, q2), [])
                first_ivs = [(w.start, w.end) for w in first_windows]
                second_ivs = [(w.start, w.end) for w in second_windows]
                if not check_link_precedes(first_ivs, second_ivs):
                    warnings.append(f"No ordered window-pair witness found for {rec.boundary_fact_id}: {source_fact}")
                    continue
                add_witness(rec, "ordered_window_pair")
                continue

            if source_fact in temporal_index:
                add_witness(rec, "temporal_crosslink_diagnostic")
                continue

            if source_fact in gs_overlap_index:
                add_witness(rec, "gs_uplink_overlap_diagnostic")
                continue

            warnings.append(f"No witness extractor matched {rec.boundary_fact_id}: {source_fact}")

    return witnesses, warnings

def collect_known_rf_component_names(sc: Scenario,
                                     rf_comp_map: Dict[str, List[str]]) -> set[str]:
    """Collect known RF component names for host-level output sanity checks."""
    names = set()
    host_ids = {sat.id for sat in sc.sats}
    for comps in rf_comp_map.values():
        names.update(comps)
    for sat in sc.sats:
        if sat.rf_component:
            names.add(sat.rf_component)
    return {name for name in names if name not in host_ids}

def assert_host_level_link_facts(facts: List[str],
                                 known_rf_components: set[str]) -> None:
    """Fail fast if emitted connectivity facts leak component-level names."""
    if not known_rf_components:
        return

    offenders: List[Tuple[str, str]] = []
    for fact in facts:
        m = _RE_LINK_CAPABLE_FACT.match(fact)
        if m:
            endpoints = [m.group(1), m.group(2)]
        else:
            m = _RE_LINK_PRECEDES_FACT.match(fact)
            if m:
                endpoints = [m.group(1), m.group(2), m.group(5), m.group(6)]
            else:
                m = _RE_TEMPORAL_CROSSLINK_STEP_FACT.match(fact)
                if m:
                    endpoints = [m.group(1), m.group(2), m.group(3)]
                else:
                    m = _RE_GS_UPLINK_OVERLAP_OPPORTUNITY_FACT.match(fact)
                    if not m:
                        continue
                    endpoints = [m.group(1), m.group(2), m.group(3)]

        leaked = [node for node in endpoints if node in known_rf_components]
        if leaked:
            offenders.append((fact, ", ".join(sorted(set(leaked)))))

    if offenders:
        details = "; ".join(
            f"{fact} [component endpoint(s): {nodes}]"
            for fact, nodes in offenders[:5]
        )
        raise ValueError(
            "Host-level link fact sanity check failed: rf_component name leaked "
            f"into emitted linkCapable/linkPrecedes fact(s): {details}"
        )

def _host_level_connectivity_endpoints(fact: str) -> Tuple[Optional[str], List[str]]:
    m = _RE_LINK_CAPABLE_FACT.match(fact)
    if m:
        return "linkCapable", [m.group(1), m.group(2)]
    m = _RE_LINK_PRECEDES_FACT.match(fact)
    if m:
        return "linkPrecedes", [m.group(1), m.group(2), m.group(5), m.group(6)]
    m = _RE_TEMPORAL_CROSSLINK_STEP_FACT.match(fact)
    if m:
        return "temporalCrosslinkStep", [m.group(1), m.group(2), m.group(3)]
    m = _RE_GS_UPLINK_OVERLAP_OPPORTUNITY_FACT.match(fact)
    if m:
        return "gsUplinkOverlapOpportunity", [m.group(1), m.group(2), m.group(3)]
    return None, []

def boundary_integration_report(
    facts: List[str],
    static_text: str,
    records: Dict[str, AssetScopeRecord],
    boundary_records: List[BoundaryFact],
    boundary_witnesses: List[BoundaryWitness],
) -> Tuple[dict, List[str]]:
    boundary_assets = {
        asset_id for asset_id, rec in records.items()
        if rec.asset_scope == ASSET_SCOPE_BOUNDARY_ONLY
    }
    checked_counts: Dict[str, int] = {}
    boundary_opportunity_refs: List[dict] = []
    for fact in facts:
        predicate, endpoints = _host_level_connectivity_endpoints(fact)
        if not predicate:
            continue
        checked_counts[predicate] = checked_counts.get(predicate, 0) + 1
        referenced_assets = sorted(boundary_assets.intersection(endpoints))
        if referenced_assets:
            boundary_opportunity_refs.append({
                "predicate": predicate,
                "fact": fact,
                "boundary_assets": referenced_assets,
            })

    witnessed_ids = {w.boundary_fact_id for w in boundary_witnesses}
    unwitnessed_ids = [
        rec.boundary_fact_id for rec in boundary_records
        if rec.boundary_fact_id not in witnessed_ids
    ]
    recorded_boundary_sources = {
        src.source_fact
        for rec in boundary_records
        for src in rec.sources
    }
    recorded_boundary_emitted_facts = {
        rec.abstract_fact
        for rec in boundary_records
    }
    unrecorded_boundary_opportunity_facts = [
        ref for ref in boundary_opportunity_refs
        if (
            ref["fact"] not in recorded_boundary_sources
            and ref["fact"] not in recorded_boundary_emitted_facts
        )
    ]
    abstract_fact_counts: Dict[str, int] = {}
    for rec in boundary_records:
        abstract_fact_counts[rec.abstract_signature] = abstract_fact_counts.get(rec.abstract_signature, 0) + 1
    duplicate_abstract_facts = [
        {"abstract_signature": signature, "count": count}
        for signature, count in sorted(abstract_fact_counts.items())
        if count > 1
    ]
    boundary_detail_evidence = collect_static_detail_evidence(static_text, boundary_assets)
    boundary_detail_leaks = [
        {"asset_id": asset_id, "facts": lines}
        for asset_id, lines in sorted(boundary_detail_evidence.items())
    ]

    warnings: List[str] = []
    if boundary_detail_leaks:
        warnings.append(
            f"{len(boundary_detail_leaks)} boundary_only asset(s) still have internal/security/control detail facts"
        )
    if unwitnessed_ids:
        warnings.append(
            "Boundary fact(s) without concrete witnesses: " + ", ".join(unwitnessed_ids)
        )
    if unrecorded_boundary_opportunity_facts:
        warnings.append(
            f"{len(unrecorded_boundary_opportunity_facts)} boundary host-level opportunity fact(s) lack provenance records"
        )
    if duplicate_abstract_facts:
        warnings.append(
            f"{len(duplicate_abstract_facts)} duplicate boundary host-level signature(s) remain after coalescing"
        )

    return {
        "phase": "phase14_host_level_all_witness_integration",
        "policy": {
            "host_level_opportunity_with_boundary_only_assets": "allowed_when_witness_backed",
            "boundary_only_internal_security_control_detail_facts": "forbidden",
            "seg_facts": "not_emitted",
            "detailed_assets": "remain host-level facts",
        },
        "checked_host_level_connectivity_counts": checked_counts,
        "boundary_fact_count": len(boundary_records),
        "boundary_source_fact_count": sum(len(rec.sources) for rec in boundary_records),
        "boundary_witness_count": len(boundary_witnesses),
        "host_level_boundary_leak_count": 0,
        "host_level_boundary_leaks": [],
        "boundary_opportunity_ref_count": len(boundary_opportunity_refs),
        "boundary_opportunity_refs": boundary_opportunity_refs,
        "boundary_detail_leak_count": len(boundary_detail_leaks),
        "boundary_detail_leaks": boundary_detail_leaks,
        "unwitnessed_boundary_fact_ids": unwitnessed_ids,
        "unrecorded_boundary_opportunity_facts": unrecorded_boundary_opportunity_facts,
        "duplicate_abstract_facts": duplicate_abstract_facts,
        "passes": (
            not boundary_detail_leaks
            and not unwitnessed_ids
            and not unrecorded_boundary_opportunity_facts
            and not duplicate_abstract_facts
        ),
        "warnings": warnings,
    }, warnings

__all__ = [name for name in globals() if not name.startswith("__")]
