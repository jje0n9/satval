# SatVAL input generator CLI.
from __future__ import annotations

import argparse
import json
import time
from itertools import combinations
from pathlib import Path
from typing import Any, Optional, List, Dict, Tuple

from .orbit_engine import OrbitEngine
from .antenna import RFPointing

from .constants import *
from .utils import *
from .models import *
from .rules import *
from .scenario import *
from .orbit import *
from .temporal import *
from .contacts import *
from .evidence import *
from .boundary import *
from .reporting import *

def main() -> None:
    ap = argparse.ArgumentParser(
        description="Generate MulVAL input.P with linkCapable facts")
    ap.add_argument("--scenario", required=True)
    ap.add_argument("--static",   required=True)
    ap.add_argument("--rules",    default=None,
                    help="SatVAL rules file used for input contracts and the default dependency index.")
    ap.add_argument("--rule-index", default=str(DEFAULT_RULE_INDEX_PATH),
                    help="Custom JSON dependency index. By default, derive the index from --rules, or use the bundled index when --rules is omitted.")
    ap.add_argument("--out",      default="output/input.P")
    ap.add_argument(
        "--contact-index",
        choices=("all_pairs", "spatial_grid"),
        default="all_pairs",
        help="ISL/contact materialization index. spatial_grid is a candidate filter; exact distance/LOS checks are unchanged.",
    )
    ap.add_argument(
        "--contact-inference",
        choices=("full", "goal_directed"),
        default="full",
        help="full materializes all satellite contact pairs; goal_directed materializes only pairs relevant to the bounded source-target query.",
    )
    ap.add_argument(
        "--contact-hop-bound",
        type=int,
        default=None,
        help="Maximum contact-edge depth for goal_directed contact inference.",
    )
    ap.add_argument(
        "--contact-source",
        default=None,
        help="Source host for goal_directed contact inference. Defaults to scenario attacker id.",
    )
    ap.add_argument(
        "--contact-target",
        default=None,
        help="Target satellite id for goal_directed contact inference.",
    )
    args = ap.parse_args()
    run_started_at = datetime.now(timezone.utc)
    run_started_monotonic = time.perf_counter()

    static_text = Path(args.static).read_text(encoding="utf-8").rstrip() + "\n"
    from satval_rules.contracts import validate_operating_modes, validate_rf_directions
    validate_rf_directions(static_text)
    validate_operating_modes(static_text)
    s_path = Path(args.scenario)
    sc     = load_scenario(s_path)
    ts     = OrbitEngine()
    ts.from_datetime(sc.time.start)
    ts.from_datetime(sc.time.end)

    base_rules_text: Optional[str] = None
    primitive_predicates: set[str] = set()
    if args.rules:
        base_rules_text = Path(args.rules).read_text(encoding="utf-8-sig")
        primitive_predicates = extract_primitive_predicates_from_rules(base_rules_text)
        if "% Reviewed semantic contracts (2026-11-05)." in base_rules_text:
            from satval_rules.inspect import validate_static_scope, contract_gaps
            validate_static_scope(static_text)
            contract_report = contract_gaps(static_text, base_rules_text)
            contract_path = Path(args.out).with_name(Path(args.out).stem + "_rule_contracts.json")
            contract_path.parent.mkdir(parents=True, exist_ok=True)
            contract_path.write_text(json.dumps(contract_report, indent=2) + "\n", encoding="utf-8")
            print("[RULE CONTRACTS] Input assumptions and possible missing branch conditions: " + str(contract_path))
    rule_index_path = Path(args.rule_index) if args.rule_index else None
    if base_rules_text and rule_index_path and rule_index_path.resolve() == DEFAULT_RULE_INDEX_PATH.resolve():
        rule_index_entries = index_rules_text(base_rules_text)
    else:
        rule_index_entries = load_rule_index(rule_index_path)
    demand_profile = build_demand_profile(
        static_text,
        rule_index_entries,
        primitive_predicates=primitive_predicates,
    )
    if demand_profile.conservative:
        print("[DEMAND] conservative demand profile active")
    else:
        print(f"[DEMAND] demanded predicates: {len(demand_profile.demanded_predicates)}")

    asset_scope_records, asset_scope_warnings = classify_asset_scopes(
        sc,
        static_text,
    )
    asset_scope_warnings.extend(
        sanitize_boundary_only_satellites(sc, asset_scope_records)
    )
    detailed_count = sum(
        1 for rec in asset_scope_records.values()
        if rec.asset_scope == ASSET_SCOPE_DETAILED
    )
    boundary_count = sum(
        1 for rec in asset_scope_records.values()
        if rec.asset_scope == ASSET_SCOPE_BOUNDARY_ONLY
    )
    print(f"[ASSET SCOPE] detailed={detailed_count} boundary_only={boundary_count}")
    for warning in asset_scope_warnings:
        print(f"[WARN] {warning}")

    rf_comp_map = extract_rf_components(static_text)
    known_rf_components = collect_known_rf_component_names(sc, rf_comp_map)
    for sat in sc.sats:
        if sat.rf_component is None and sat.id in rf_comp_map:
            comps = rf_comp_map[sat.id]
            sat.rf_component = comps[0]
            if len(comps) > 1:
                print(f"[WARN] {sat.id} has multiple RF components in static facts: {comps}")

    sky_sats = {
        sat.id: ts.satellite(sat.tle_l1, sat.tle_l2, sat.tle_name)
        for sat in sc.sats
    }
    pointing = RFPointing(sc, ts, sky_sats)

    times       = iter_times(sc.time.start, sc.time.end, sc.time.step_s)
    rogue_pairs = [(r, t) for r in sc.rogue_sats for t in sc.normal_sats]
    tle_only_contact_mode = _demand_is_tle_only_contact_exposure(
        demand_profile,
        args.contact_inference,
    )
    sat_position_cache: Optional[Dict[str, Any]] = None
    if args.contact_inference == "goal_directed" and (
        _demand_requires_isl_materialization(demand_profile, args.contact_inference)
    ):
        t_sf_all = ts.from_datetimes(times)
        sat_position_cache = _build_sat_position_cache(
            sky_sats,
            [sat.id for sat in sc.sats],
            t_sf_all,
        )
        print(f"[POSITION CACHE] cached {len(sat_position_cache)} satellite time-series arrays for this run")

    all_facts: List[str] = []
    time_data: List[dict] = []
    window_registry: List[LinkWindowFact] = []
    gs_uplink_overlap_data: List[dict] = []

    GROUND_KEYS = ["att_ul", "sat_dl"]
    if sc.gs:
        GROUND_KEYS += ["sat_gs", "att_gs", "gs_sat"]
    GROUND_DESC = {
        "att_ul": "att->sat  uplink  ",
        "sat_dl": "sat->att  downlink",
        "sat_gs": "sat->gs   downlink",
        "att_gs": "att->gs   dl_jam  ",
        "gs_sat": "gs->sat   uplink  ",
    }

    print(f"\n[GROUND ATT] {len(sc.normal_sats)} normal sats x {len(times)} steps")
    if tle_only_contact_mode:
        print("[GROUND ATT] skipped RF/linkBudget materialization for orbital-contact goal")
    for sat in ([] if tle_only_contact_mode else sc.normal_sats):
        sky = sky_sats[sat.id]
        print(f"\n  [SAT] {sat.id}")
        series = {k: {} for k in GROUND_KEYS}

        for dt in times:
            fl = eval_ground_flags(sc, sat, sky, ts, dt, pointing)
            series["att_ul"][dt] = fl.att_ul
            series["sat_dl"][dt] = fl.sat_dl
            if sc.gs:
                series["sat_gs"][dt] = fl.sat_gs
                series["att_gs"][dt] = fl.att_gs
                series["gs_sat"][dt] = fl.gs_sat

        ivs = {k: collect_intervals(series[k], sc.time.step_s) for k in GROUND_KEYS}

        for k in GROUND_KEYS:
            p_cnt = sum(1 for (p, _) in series[k].values() if p)
            f_cnt = sum(1 for (_, f) in series[k].values() if f)
            if p_cnt or f_cnt:
                p_ivs, f_ivs = ivs[k]
                print(f"    {GROUND_DESC[k]}  "
                      f"phys={p_cnt:5d}steps/{len(p_ivs)}ivs  "
                      f"frame={f_cnt:5d}steps/{len(f_ivs)}ivs")

        all_facts += make_ground_facts(sc, sat, ivs, time_data, window_registry)

    ROGUE_KEYS = ["rogue_ul", "target_dl", "rogue_gs"]
    ROGUE_DESC = {
        "rogue_ul":  "rogue->target uplink  ",
        "target_dl": "target->rogue downlink",
        "rogue_gs":  "rogue->gs     dl_jam  ",
    }

    if rogue_pairs and not tle_only_contact_mode:
        print(f"\n[ROGUE SAT]  {len(rogue_pairs)} rogue-target pairs")
        for rogue, target in rogue_pairs:
            sky_r = sky_sats[rogue.id]
            sky_t = sky_sats[target.id]
            print(f"\n  [ROGUE={rogue.id} -> TARGET={target.id}]")
            series = {k: {} for k in ROGUE_KEYS}

            for dt in times:
                fl = eval_rogue_flags(sc, rogue, sky_r, target, sky_t, ts, dt, pointing)
                series["rogue_ul"][dt]  = fl.rogue_ul
                series["target_dl"][dt] = fl.target_dl
                series["rogue_gs"][dt]  = fl.rogue_gs

            ivs = {k: collect_intervals(series[k], sc.time.step_s) for k in ROGUE_KEYS}

            for k in ROGUE_KEYS:
                p_cnt = sum(1 for (p, _) in series[k].values() if p)
                f_cnt = sum(1 for (_, f) in series[k].values() if f)
                if p_cnt or f_cnt:
                    p_ivs, f_ivs = ivs[k]
                    print(f"    {ROGUE_DESC[k]}  "
                          f"phys={p_cnt:5d}steps/{len(p_ivs)}ivs  "
                          f"frame={f_cnt:5d}steps/{len(f_ivs)}ivs")

            gs_id = sc.gs.id if sc.gs else None
            all_facts += make_rogue_facts(rogue, target, gs_id, ivs, time_data, window_registry)

    isl_ivs_map_phys: Dict[Tuple[str, str], List[Tuple[datetime, datetime]]] = {}
    isl_ivs_map_frame: Dict[Tuple[str, str], List[Tuple[datetime, datetime]]] = {}

    emit_orbital_contacts = "orbitalContact" in _demanded_link_predicate_set(demand_profile)
    if _demand_requires_isl_materialization(demand_profile, args.contact_inference):
        isl_facts, isl_ivs_map_phys, isl_ivs_map_frame, contact_index_stats = materialize_isl_contacts(
            sc,
            sky_sats,
            times,
            ts,
            asset_scope_records,
            args.contact_index,
            args.contact_inference,
            args.contact_hop_bound,
            args.contact_source or sc.att_id,
            args.contact_target,
            time_data,
            window_registry,
            emit_orbital_contacts=emit_orbital_contacts,
            emit_legacy_isl_facts=not tle_only_contact_mode,
            sat_position_cache=sat_position_cache,
        )
        all_facts += isl_facts
    else:
        total_pairs = len(sc.sats) * (len(sc.sats) - 1) // 2
        contact_index_stats = ContactIndexStats(
            contact_index=args.contact_index,
            contact_inference=args.contact_inference,
            contact_hop_bound=args.contact_hop_bound,
            contact_source=args.contact_source or sc.att_id,
            contact_target=args.contact_target,
            satellite_count=len(sc.sats),
            timestep_count=len(times),
            total_pair_count=total_pairs,
            pair_time_count=total_pairs * len(times),
        )
        print("\n[ISL] skipped: no demanded detailed/legacy ISL predicate in rule-index demand profile")

    if isl_ivs_map_frame and _demand_requires_link_precedes(demand_profile):
        print(f"\n[LINK PRECEDES]  checking frame-level time-order for hop chains")
        A = sc.att_id
        G = sc.gs_id

        for sat in sc.normal_sats:
            # All emitted hop-ordering facts are host-level only.
            S = sat.id

            for (sa_id, sb_id), isl_frame in isl_ivs_map_frame.items():
                if sa_id != S:
                    continue

                att_rf_ivs: List[Tuple[datetime, datetime]] = []
                for td in time_data:
                    if ("windows" in td
                        and td.get("from") == A and td.get("to") == S
                        and td.get("direction") == "uplink"
                        and td.get("quality") == QUAL_FRAME):
                        for w in td["windows"]:
                            ws = parse_utc(w["start"])
                            we = parse_utc(w["end"])
                            if ws and we:
                                att_rf_ivs.append((ws, we))

                if not att_rf_ivs:
                    continue

                target_id = sb_id

                out_lp = make_link_precedes_facts(
                    A, S, "uplink", QUAL_FRAME, att_rf_ivs,
                    S, target_id, "isl", QUAL_FRAME, isl_frame,
                )
                if out_lp:
                    all_facts += out_lp
                    print(
                        f"    linkPrecedes: {A}->{S} uplink/frame -> "
                        f"{S}->{target_id} isl/frame ok"
                    )
                    lp_td = collect_link_precedes_time_data(
                        A, S, "uplink", QUAL_FRAME,
                        S, target_id, "isl", QUAL_FRAME,
                        att_rf_ivs, isl_frame,
                    )
                    if lp_td:
                        time_data.append(lp_td)
                else:
                    print(
                        f"    linkPrecedes: {A}->{S} uplink/frame -> "
                        f"{S}->{target_id} isl/frame time-order infeasible"
                    )

            if G:
                gs_ul_ivs: List[Tuple[datetime, datetime]] = []
                for td in time_data:
                    if ("windows" in td
                        and td.get("from") == G and td.get("to") == S
                        and td.get("direction") == "uplink"
                        and td.get("quality") == QUAL_FRAME):
                        for w in td["windows"]:
                            ws = parse_utc(w["start"])
                            we = parse_utc(w["end"])
                            if ws and we:
                                gs_ul_ivs.append((ws, we))

                if gs_ul_ivs:
                    for (sa_id, sb_id), isl_frame in isl_ivs_map_frame.items():
                        if sa_id != S:
                            continue
                        target_id = sb_id
                        out_lp = make_link_precedes_facts(
                            G, S, "uplink", QUAL_FRAME, gs_ul_ivs,
                            S, target_id, "isl", QUAL_FRAME, isl_frame,
                        )
                        if out_lp:
                            all_facts += out_lp
                            print(
                                f"    linkPrecedes: {G}->{S} uplink/frame -> "
                                f"{S}->{target_id} isl/frame ok"
                            )
                            lp_td = collect_link_precedes_time_data(
                                G, S, "uplink", QUAL_FRAME,
                                S, target_id, "isl", QUAL_FRAME,
                                gs_ul_ivs, isl_frame,
                            )
                            if lp_td:
                                time_data.append(lp_td)

    if isl_ivs_map_frame and _demand_requires_link_precedes(demand_profile):
        print(f"\n[ISL MULTI-HOP]  checking ISL-to-ISL frame-level time-order")
        checked = set()
        for (a, b), ivs_ab in isl_ivs_map_frame.items():
            for (b2, c), ivs_bc in isl_ivs_map_frame.items():
                if b != b2 or a == c:
                    continue
                hop_key = (a, b, c)
                if hop_key in checked:
                    continue
                checked.add(hop_key)

                out_lp = make_link_precedes_facts(
                    a, b, "isl", QUAL_FRAME, ivs_ab,
                    b, c, "isl", QUAL_FRAME, ivs_bc,
                )
                if out_lp:
                    all_facts += out_lp
                    print(f"    linkPrecedes: {a}->{b} isl -> {b}->{c} isl ok")
                    lp_td = collect_link_precedes_time_data(
                        a, b, "isl", QUAL_FRAME,
                        b, c, "isl", QUAL_FRAME,
                        ivs_ab, ivs_bc,
                    )
                    if lp_td:
                        time_data.append(lp_td)
                else:
                    print(f"    linkPrecedes: {a}->{b} isl -> {b}->{c} isl time-order infeasible")

    # Concrete window IDs are kept out of MulVAL to prevent graph explosion.
    # Preprocessing checks window-level ordering/overlap and emits one summary
    # fact per logical temporal opportunity.
    satellite_ids = {sat.id for sat in sc.sats}
    if _demand_requires_temporal_crosslink(demand_profile):
        temporal_crosslink_facts, temporal_crosslink_data = make_temporal_crosslink_step_facts_and_data(
            window_registry,
            satellite_ids,
            seed_satellite_sources={sat.id for sat in sc.rogue_sats},
            period_start=sc.time.start,
        )
        if temporal_crosslink_facts:
            all_facts += temporal_crosslink_facts
            print(f"\n[TEMPORAL CROSSLINK] emitted {len(temporal_crosslink_facts)} compressed temporal step facts")
    else:
        temporal_crosslink_data = []

    ground_station_ids = {sc.gs_id} if sc.gs_id else set()
    if _demand_requires_gs_overlap(demand_profile):
        gs_overlap_facts, gs_uplink_overlap_data = make_gs_uplink_overlap_opportunity_facts_and_data(
            window_registry,
            sc.time.step_s,
            ground_station_ids,
        )
        if gs_overlap_facts:
            all_facts += gs_overlap_facts
            print(f"\n[GS UPLINK OVERLAP] emitted {len(gs_overlap_facts)} compressed overlap opportunity facts")
    else:
        gs_uplink_overlap_data = []

    all_facts, boundary_fact_records, boundary_fact_warnings = compile_host_gated_boundary_facts(
        all_facts,
        asset_scope_records,
        demand_profile,
    )
    if boundary_fact_records:
        emitted_boundary_count = sum(1 for rec in boundary_fact_records if rec.emitted_to_input)
        metadata_only_boundary_count = len(boundary_fact_records) - emitted_boundary_count
        print(
            f"\n[HOST-GATED BOUNDARY] emitted {emitted_boundary_count} "
            "witness-backed boundary host-level opportunity facts "
            f"({metadata_only_boundary_count} metadata-only)"
        )
    for warning in boundary_fact_warnings:
        print(f"[WARN] {warning}")

    boundary_witnesses, boundary_witness_warnings = build_boundary_witnesses(
        boundary_fact_records,
        window_registry,
        temporal_crosslink_data,
        gs_uplink_overlap_data,
    )
    if boundary_witnesses:
        print(f"[BOUNDARY WITNESS] recorded {len(boundary_witnesses)} concrete witnesses")
    for warning in boundary_witness_warnings:
        print(f"[WARN] {warning}")

    seen = set()
    unique_facts = []
    for f in all_facts:
        if f not in seen:
            seen.add(f)
            unique_facts.append(f)
    all_facts = unique_facts

    assert_host_level_link_facts(all_facts, known_rf_components)
    boundary_integration, boundary_integration_warnings = boundary_integration_report(
        all_facts,
        static_text,
        asset_scope_records,
        boundary_fact_records,
        boundary_witnesses,
    )
    for warning in boundary_integration_warnings:
        print(f"[WARN] {warning}")
    if not boundary_integration["passes"]:
        raise ValueError(
            "Boundary/detailed integration validation failed; see "
            "boundary_detail_leaks, unwitnessed_boundary_fact_ids, "
            "unrecorded_boundary_opportunity_facts, or duplicate_abstract_facts"
        )

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    rogue_ids  = [s.id for s in sc.rogue_sats]
    normal_ids = [s.id for s in sc.normal_sats]

    gs_overlap_header = ""
    if sc.gs:
        gs_overlap_header = (
            f"% gsUplinkOverlapOpportunity(SrcHost, GS, Sat).\n"
            f"% SrcHost uplink overlaps a legitimate GS uplink to the same satellite.\n"
        )

    header = (
        f"% generated by generate_input_p.py (v4 compressed temporal facts)\n"
        f"% scenario    : {s_path.name}\n"
        f"% period      : {iso_z(sc.time.start)} ~ {iso_z(sc.time.end)}\n"
        f"% normal sats : {normal_ids}\n"
        f"% rogue  sats : {rogue_ids}\n"
        f"% step_s      : {sc.time.step_s}\n\n"
        f"% linkCapable(From, To, Direction, Quality).\n"
        f"% NOTE: linkCapable endpoints are host-level nodes only.\n"
        f"%       Never emit rf_component names here; compLinkCapable/6 is rule-derived.\n"
        f"% Quality: phys  = LOS + link budget + frequency overlap.\n"
        f"%          frame = phys + modulation/waveform/protocol compatibility.\n\n"
        f"% linkPrecedes(F1,T1,D1,Q1, F2,T2,D2,Q2).\n"
        f"% NOTE: linkPrecedes uses host-level From/To nodes only.\n"
        f"% A feasible first link window ends before a feasible second link window starts.\n\n"
        f"% temporalCrosslinkStep(Src, RelaySat, TargetSat).\n"
        f"% Frame-level temporal opportunity: Src reaches RelaySat, then RelaySat can send\n"
        f"% frame-compatible ISL traffic to TargetSat. Rules still decide compromise/service exposure.\n"
        f"{gs_overlap_header}"
        f"% Boundary-only satellites may appear in host-level opportunity facts\n"
        f"% only when backed by concrete orbital/contact witnesses. Internal component,\n"
        f"% service, vulnerability, control, or compromise facts are not emitted for\n"
        f"% boundary-only assets.\n"
        f"% Concrete window IDs are stored only in time_analysis.json, not in input.P.\n\n"
        f"% Time details are stored in time_analysis.json.\n\n"
    )

    content = (
        header
        + "% static facts\n"
        + static_text
        + "\n% dynamic facts\n"
        + "\n".join(all_facts).rstrip() + "\n"
    )
    out_path.write_text(content, encoding="utf-8")
    print(f"\n[OK] {out_path}  ({len(all_facts)} facts)")

    time_json_path = out_path.with_name(out_path.stem + "_time_analysis.json")
    time_report = {
        "orbit_engine": ts.identity,
        "rf_pointing": pointing.report(),
        "scenario": s_path.name,
        "period": {
            "start": iso_z(sc.time.start),
            "end": iso_z(sc.time.end),
        },
        "step_s": sc.time.step_s,
        "contact_index": args.contact_index,
        "contact_materialization": contact_index_stats.to_json(),
        "links": [td for td in time_data if "windows" in td],
        "windowed_links": collect_window_registry_time_data(window_registry),
        "temporal_crosslink_steps": temporal_crosslink_data,
        "multi_pass": [td for td in time_data if "chains" in td],
    }
    if sc.gs:
        time_report["gs_uplink_overlap_opportunities"] = gs_uplink_overlap_data
    time_json_path.write_text(
        json.dumps(time_report, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )
    print(f"[OK] {time_json_path}")

    demand_json_path = out_path.with_name(out_path.stem + "_demand_profile.json")
    demand_report = demand_profile.to_json()
    demand_report["rule_index"] = str(rule_index_path) if rule_index_path else None
    demand_report["rules"] = str(Path(args.rules)) if args.rules else None
    demand_json_path.write_text(
        json.dumps(demand_report, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )
    print(f"[OK] {demand_json_path}")

    asset_scope_json_path = out_path.with_name(out_path.stem + "_asset_scope_map.json")
    asset_scope_json_path.write_text(
        json.dumps(
            asset_scope_report(sc, asset_scope_records, asset_scope_warnings, demand_profile),
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"[OK] {asset_scope_json_path}")

    combined_rules_path: Optional[Path] = None
    if args.rules:
        combined_rules_path = out_path.with_name(out_path.stem + "_rules.P")
        rules_text = base_rules_text if base_rules_text is not None else Path(args.rules).read_text(encoding="utf-8-sig")
        combined_rules_path.write_text(
            rules_text.rstrip() + "\n",
            encoding="utf-8",
        )
        print(f"[OK] {combined_rules_path}")

    csv_path = out_path.with_suffix(".summary.csv")
    with csv_path.open("w", encoding="utf-8") as f:
        f.write("from,to,direction,quality,total_passes,total_duration_sec\n")
        for td in time_data:
            if "windows" in td:
                f.write(f"{td['from']},{td['to']},{td['direction']},"
                        f"{td['quality']},{td['total_passes']},"
                        f"{td['total_duration_sec']:.0f}\n")
    print(f"[OK] {csv_path}")

    preprocessing_metadata_json_path = out_path.with_name(out_path.stem + "_preprocessing_metadata.json")
    run_finished_at = datetime.now(timezone.utc)
    output_paths = {
        "input": out_path,
        "time_analysis": time_json_path,
        "demand_profile": demand_json_path,
        "asset_scope_map": asset_scope_json_path,
        "rules": combined_rules_path,
        "summary_csv": csv_path,
        "preprocessing_metadata": preprocessing_metadata_json_path,
    }
    preprocessing_metadata_json_path.write_text(
        json.dumps(
            {"orbit_engine": ts.identity, **preprocessing_metadata_report(
                args=args,
                sc=sc,
                demand_profile=demand_profile,
                asset_scope_records=asset_scope_records,
                asset_scope_warnings=asset_scope_warnings,
                boundary_fact_records=boundary_fact_records,
                boundary_fact_warnings=boundary_fact_warnings,
                boundary_witnesses=boundary_witnesses,
                boundary_witness_warnings=boundary_witness_warnings,
                boundary_integration=boundary_integration,
                boundary_integration_warnings=boundary_integration_warnings,
                output_paths=output_paths,
                contact_index_stats=contact_index_stats,
                run_started_at=run_started_at,
                run_finished_at=run_finished_at,
                elapsed_sec=time.perf_counter() - run_started_monotonic,
            )},
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"[OK] {preprocessing_metadata_json_path}")

    print(f"\n[DONE]")

__all__ = [name for name in globals() if not name.startswith("__")]
