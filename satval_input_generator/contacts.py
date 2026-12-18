# SatVAL contact materialization.
from __future__ import annotations

import time
from collections import defaultdict
from datetime import datetime
from itertools import combinations
from typing import Any, Optional, List, Dict, Tuple

from .orbit_engine import SatelliteOrbit
from .antenna import RFPointing

from .constants import *
from .models import *
from .utils import *
from .orbit import *
from .scenario import *
from .temporal import *

def _pf(phys: bool, frame_cond: bool) -> Tuple[bool, bool]:
    return (phys, phys and frame_cond)

@dataclass
class GroundAttFlags:
    att_ul: Tuple[bool, bool] = (False, False)
    sat_dl: Tuple[bool, bool] = (False, False)
    sat_gs: Tuple[bool, bool] = (False, False)
    att_gs: Tuple[bool, bool] = (False, False)
    gs_sat: Tuple[bool, bool] = (False, False)

def eval_ground_flags(sc: Scenario, sat: SatCfg, sky: SatelliteOrbit,
                      ts, dt: datetime, pointing=None) -> GroundAttFlags:
    pointing = pointing or RFPointing(sc, ts, {sat.id: sky})
    t      = ts.from_datetime(dt)
    if sc.att.lat is None or sc.att.lon is None:
        att_tp = None
    else:
        att_tp = ts.ground_site(sc.att.lat, sc.att.lon, elevation_m=sc.att.alt_m)
    gs_tp  = (ts.ground_site(sc.gs.lat, sc.gs.lon, elevation_m=sc.gs.alt_m)
              if sc.gs and sc.gs.lat is not None and sc.gs.lon is not None
              else None)

    vis_att = (elevation_deg(att_tp, sky, t) >= sc.att.min_elev_att
               if att_tp else False)
    vis_gs  = (elevation_deg(gs_tp, sky, t) >= sc.att.min_elev_gs
               if gs_tp else False)
    d_att    = slant_range_km(att_tp, sky, t) if att_tp else float("inf")
    d_gs     = slant_range_km(gs_tp, sky, t) if gs_tp else float("inf")
    d_att_gs = (ground_dist_km(sc.att.lat, sc.att.lon,
                               sc.gs.lat, sc.gs.lon)
                if att_tp and gs_tp else float("inf"))
    gate_4 = (vis_att and vis_gs) if sc.require_both else True
    rng_4  = sc.gs_att_max_km is None or d_att_gs <= sc.gs_att_max_km

    fl = GroundAttFlags()

    f = fhz(sc, sc.att.ul_tx_freq)
    if all_present(f, sc.att.ul_tx_pw, sc.att.ul_tx_gain,
                   sat.ul_rx_gain, sat.ul_rx_bw, sat.ul_rx_nf):
        req = resolve_snr(sat.ul_rx_snr, sat.ul_rx_cn0, sat.ul_rx_bw)
        if req is not None:
            prx  = rx_power_dbm(sc.att.ul_tx_pw, sc.att.ul_tx_gain,
                                 sat.ul_rx_gain, f, d_att)
            sens = sensitivity_dbm(sat.ul_rx_bw, sat.ul_rx_nf, req)
            prx = pointing.apply(sc.att.id, sat.id, t, prx, sens, vis_att and
                                 band_overlap(f, sc.att.ul_tx_bw, fhz(sc, sat.ul_rx_freq), sat.ul_rx_bw), 'uplink')
            phys = (vis_att
                    and (prx - sens) >= REQUIRED_MARGIN_DB
                    and band_overlap(fhz(sc, sc.att.ul_tx_freq), sc.att.ul_tx_bw,
                                     fhz(sc, sat.ul_rx_freq),   sat.ul_rx_bw))
            frame = (_in_list(sc.att.ul_tx_mod, sat.ul_rx_mods)
                     and _in_list(sc.att.ul_tx_wf, sat.ul_rx_wfs))
            fl.att_ul = _pf(phys, frame)

    f = fhz(sc, sc.att.dl_rx_freq)
    if all_present(f, sc.att.dl_rx_gain, sc.att.dl_rx_bw, sc.att.dl_rx_nf,
                   sat.dl_tx_pw, sat.dl_tx_gain):
        req = resolve_snr(sc.att.dl_rx_snr, sc.att.dl_rx_cn0, sc.att.dl_rx_bw)
        if req is not None:
            prx  = rx_power_dbm(sat.dl_tx_pw, sat.dl_tx_gain,
                                 sc.att.dl_rx_gain, f, d_att)
            sens = sensitivity_dbm(sc.att.dl_rx_bw, sc.att.dl_rx_nf, req)
            prx = pointing.apply(sat.id, sc.att.id, t, prx, sens, vis_att and
                                 band_overlap(fhz(sc, sat.dl_tx_freq), sat.dl_tx_bw, f, sc.att.dl_rx_bw), 'downlink')
            phys = (vis_att
                    and (prx - sens) >= REQUIRED_MARGIN_DB
                    and band_overlap(fhz(sc, sat.dl_tx_freq), sat.dl_tx_bw,
                                     f, sc.att.dl_rx_bw))
            frame = (_in_list(sc.att.dl_rx_mod, sat.dl_tx_mods)
                     and _in_list(sc.att.dl_rx_wf, sat.dl_tx_wfs))
            fl.sat_dl = _pf(phys, frame)

    if gs_tp and sc.gs:
        f = fhz(sc, sat.dl_tx_freq)
        if all_present(f, sat.dl_tx_pw, sat.dl_tx_gain,
                       sc.gs.dl_rx_gain, sc.gs.dl_rx_bw, sc.gs.dl_rx_nf):
            req = resolve_snr(sc.gs.dl_rx_snr, sc.gs.dl_rx_cn0, sc.gs.dl_rx_bw)
            if req is not None:
                prx  = rx_power_dbm(sat.dl_tx_pw, sat.dl_tx_gain,
                                    sc.gs.dl_rx_gain, f, d_gs)
                sens = sensitivity_dbm(sc.gs.dl_rx_bw, sc.gs.dl_rx_nf, req)
                prx = pointing.apply(sat.id, sc.gs.id, t, prx, sens, vis_gs and
                                     band_overlap(f, sat.dl_tx_bw, f, sc.gs.dl_rx_bw), 'downlink')
                phys = (vis_gs
                        and (prx - sens) >= REQUIRED_MARGIN_DB
                        and band_overlap(fhz(sc, sat.dl_tx_freq), sat.dl_tx_bw,
                                         f, sc.gs.dl_rx_bw))
                frame = (_lists_overlap(sat.dl_tx_mods, sc.gs.dl_rx_mods)
                         and _lists_overlap(sat.dl_tx_wfs, sc.gs.dl_rx_wfs))
                fl.sat_gs = _pf(phys, frame)

    if gs_tp and sc.gs and gate_4 and rng_4:
        f = fhz(sc, sc.att.dl_tx_freq)
        gs_rx_eff = (sc.gs.dl_rx_gain - (0.0 if sc.gs.antenna else sc.sidelobe_db)
                     if sc.gs.dl_rx_gain is not None else None)
        if all_present(f, sc.att.dl_tx_pw, sc.att.dl_tx_gain,
                       gs_rx_eff, sc.gs.dl_rx_bw, sc.gs.dl_rx_nf):
            req = resolve_snr(sc.gs.dl_rx_snr, sc.gs.dl_rx_cn0, sc.gs.dl_rx_bw)
            if req is not None:
                prx  = rx_power_dbm(sc.att.dl_tx_pw, sc.att.dl_tx_gain,
                                    gs_rx_eff, f, d_att_gs)
                sens = sensitivity_dbm(sc.gs.dl_rx_bw, sc.gs.dl_rx_nf, req)
                prx = pointing.apply(sc.att.id, sc.gs.id, t, prx, sens,
                                     band_overlap(f, sc.att.dl_tx_bw, fhz(sc, sat.dl_tx_freq), sc.gs.dl_rx_bw), 'downlink')
                phys = ((prx - sens) >= REQUIRED_MARGIN_DB
                        and band_overlap(fhz(sc, sc.att.dl_tx_freq), sc.att.dl_tx_bw,
                                         fhz(sc, sat.dl_tx_freq),    sc.gs.dl_rx_bw))
                frame = (_in_list(sc.att.dl_tx_mod, sc.gs.dl_rx_mods)
                         and _in_list(sc.att.dl_tx_wf, sc.gs.dl_rx_wfs))
                fl.att_gs = _pf(phys, frame)

    if gs_tp and sc.gs:
        f = fhz(sc, sc.gs.ul_tx_freq or sat.ul_rx_freq)
        if all_present(f, sc.gs.ul_tx_pw, sc.gs.ul_tx_gain,
                       sat.ul_rx_gain, sat.ul_rx_bw, sat.ul_rx_nf):
            req = resolve_snr(sat.ul_rx_snr, sat.ul_rx_cn0, sat.ul_rx_bw)
            if req is not None:
                prx  = rx_power_dbm(sc.gs.ul_tx_pw, sc.gs.ul_tx_gain,
                                    sat.ul_rx_gain, f, d_gs)
                sens = sensitivity_dbm(sat.ul_rx_bw, sat.ul_rx_nf, req)
                prx = pointing.apply(sc.gs.id, sat.id, t, prx, sens, vis_gs and
                                     band_overlap(f, sc.gs.ul_tx_bw, fhz(sc, sat.ul_rx_freq), sat.ul_rx_bw), 'uplink')
                phys = (vis_gs
                        and (prx - sens) >= REQUIRED_MARGIN_DB
                        and band_overlap(f, sc.gs.ul_tx_bw,
                                         fhz(sc, sat.ul_rx_freq), sat.ul_rx_bw))
                frame = (_in_list(sc.gs.ul_tx_mod, sat.ul_rx_mods)
                         and _in_list(sc.gs.ul_tx_wf, sat.ul_rx_wfs))
                fl.gs_sat = _pf(phys, frame)

    return fl

@dataclass
class RogueAttFlags:
    rogue_ul: Tuple[bool, bool] = (False, False)
    target_dl: Tuple[bool, bool] = (False, False)
    rogue_gs: Tuple[bool, bool] = (False, False)

def eval_rogue_flags(sc: Scenario,
                     rogue: SatCfg, sky_rogue: SatelliteOrbit,
                     target: SatCfg, sky_target: SatelliteOrbit,
                     ts, dt: datetime, pointing=None) -> RogueAttFlags:
    pointing = pointing or RFPointing(sc, ts, {rogue.id: sky_rogue, target.id: sky_target})
    t = ts.from_datetime(dt)

    los_rt  = sat_sat_los_clear(sky_rogue, sky_target, t)
    d_rt    = sat_sat_dist_km(sky_rogue, sky_target, t)

    fl = RogueAttFlags()

    f = fhz(sc, rogue.ul_tx_freq or rogue.dl_tx_freq)
    if all_present(f, rogue.ul_tx_pw, rogue.ul_tx_gain,
                   target.ul_rx_gain, target.ul_rx_bw, target.ul_rx_nf):
        req = resolve_snr(target.ul_rx_snr, target.ul_rx_cn0, target.ul_rx_bw)
        if req is not None:
            prx  = rx_power_dbm(rogue.ul_tx_pw, rogue.ul_tx_gain,
                                 target.ul_rx_gain, f, d_rt)
            sens = sensitivity_dbm(target.ul_rx_bw, target.ul_rx_nf, req)
            prx = pointing.apply(rogue.id, target.id, t, prx, sens, los_rt and
                                 band_overlap(f, rogue.ul_tx_bw, fhz(sc, target.ul_rx_freq), target.ul_rx_bw), 'uplink')
            phys = (los_rt
                    and (prx - sens) >= REQUIRED_MARGIN_DB
                    and band_overlap(fhz(sc, rogue.ul_tx_freq or rogue.dl_tx_freq),
                                     rogue.ul_tx_bw,
                                     fhz(sc, target.ul_rx_freq),
                                     target.ul_rx_bw))
            frame = (_in_list(rogue.ul_tx_mod, target.ul_rx_mods)
                     and _in_list(rogue.ul_tx_wf, target.ul_rx_wfs))
            fl.rogue_ul = _pf(phys, frame)

    f = fhz(sc, target.dl_tx_freq)
    if all_present(f, target.dl_tx_pw, target.dl_tx_gain,
                   rogue.ul_rx_gain, rogue.ul_rx_bw, rogue.ul_rx_nf):
        req = resolve_snr(rogue.ul_rx_snr, rogue.ul_rx_cn0, rogue.ul_rx_bw)
        if req is not None:
            prx  = rx_power_dbm(target.dl_tx_pw, target.dl_tx_gain,
                                 rogue.ul_rx_gain, f, d_rt)
            sens = sensitivity_dbm(rogue.ul_rx_bw, rogue.ul_rx_nf, req)
            prx = pointing.apply(target.id, rogue.id, t, prx, sens, los_rt and
                                 band_overlap(f, target.dl_tx_bw, fhz(sc, rogue.ul_rx_freq), rogue.ul_rx_bw), 'downlink')
            phys = (los_rt
                    and (prx - sens) >= REQUIRED_MARGIN_DB
                    and band_overlap(fhz(sc, target.dl_tx_freq), target.dl_tx_bw,
                                     fhz(sc, rogue.ul_rx_freq),  rogue.ul_rx_bw))
            frame = (_lists_overlap(target.dl_tx_mods, rogue.ul_rx_mods)
                     and _lists_overlap(target.dl_tx_wfs, rogue.ul_rx_wfs))
            fl.target_dl = _pf(phys, frame)

    if sc.gs and sc.gs.lat is not None and sc.gs.lon is not None:
        gs_tp = ts.ground_site(sc.gs.lat, sc.gs.lon, elevation_m=sc.gs.alt_m)
        e_gs  = elevation_deg(gs_tp, sky_rogue, t)
        vis_gs_from_rogue = e_gs >= 0.0

        f = fhz(sc, rogue.dl_tx_freq)
        if all_present(f, rogue.dl_tx_pw, rogue.dl_tx_gain,
                       sc.gs.dl_rx_gain, sc.gs.dl_rx_bw, sc.gs.dl_rx_nf):
            req = resolve_snr(sc.gs.dl_rx_snr, sc.gs.dl_rx_cn0, sc.gs.dl_rx_bw)
            if req is not None:
                d_rogue_gs = sat_gs_dist_km(sky_rogue, gs_tp, t)
                prx  = rx_power_dbm(rogue.dl_tx_pw, rogue.dl_tx_gain,
                                    sc.gs.dl_rx_gain,
                                    f, d_rogue_gs)
                sens = sensitivity_dbm(sc.gs.dl_rx_bw, sc.gs.dl_rx_nf, req)
                prx = pointing.apply(rogue.id, sc.gs.id, t, prx, sens, vis_gs_from_rogue and
                                     band_overlap(f, rogue.dl_tx_bw, fhz(sc, target.dl_tx_freq), sc.gs.dl_rx_bw), 'downlink')
                phys = (vis_gs_from_rogue
                        and (prx - sens) >= REQUIRED_MARGIN_DB
                        and band_overlap(fhz(sc, rogue.dl_tx_freq), rogue.dl_tx_bw,
                                         fhz(sc, target.dl_tx_freq), sc.gs.dl_rx_bw))
                frame = (_lists_overlap(rogue.dl_tx_mods, sc.gs.dl_rx_mods)
                         and _lists_overlap(rogue.dl_tx_wfs, sc.gs.dl_rx_wfs))
                fl.rogue_gs = _pf(phys, frame)

    return fl

def _source_relay_geometry_intervals(
    sc: Scenario,
    sky_sats: Dict[str, SatelliteOrbit],
    times: List[datetime],
    source_id: str,
    relay_id: str,
    ts,
    t_sf=None,
    sat_position_cache: Optional[Dict[str, Any]] = None,
) -> Tuple[List[Tuple[datetime, datetime]], Optional[str]]:
    relay_sky = sky_sats.get(relay_id)
    if relay_sky is None:
        return [], None

    contact_times: List[datetime] = []
    basis: Optional[str] = None
    if t_sf is None:
        t_sf = ts.from_datetimes(times)

    if source_id == sc.att_id and sc.att.lat is not None and sc.att.lon is not None:
        obs = ts.ground_site(sc.att.lat, sc.att.lon, elevation_m=sc.att.alt_m)
        min_elev = sc.att.min_elev_att
        elevations = relay_sky.elevations_deg(obs, t_sf)
        intervals = _intervals_from_mask(times, elevations >= min_elev, sc.time.step_s)
        return intervals, "ground_satellite_geometry_contact"
    elif sc.gs and source_id == sc.gs_id and sc.gs.lat is not None and sc.gs.lon is not None:
        obs = ts.ground_site(sc.gs.lat, sc.gs.lon, elevation_m=sc.gs.alt_m)
        min_elev = sc.att.min_elev_gs
        elevations = relay_sky.elevations_deg(obs, t_sf)
        intervals = _intervals_from_mask(times, elevations >= min_elev, sc.time.step_s)
        return intervals, "ground_satellite_geometry_contact"
    elif source_id in sky_sats:
        source_sky = sky_sats[source_id]
        pa = (
            sat_position_cache[source_id]
            if sat_position_cache and source_id in sat_position_cache
            else _sat_positions_array_km(source_sky, t_sf)
        )
        pb = (
            sat_position_cache[relay_id]
            if sat_position_cache and relay_id in sat_position_cache
            else _sat_positions_array_km(relay_sky, t_sf)
        )
        return (
            _sat_sat_physical_intervals_from_arrays(
                sc,
                times,
                pa,
                pb,
            ),
            "tle_physical_contact",
        )

    return build_intervals(contact_times, sc.time.step_s), basis

def make_ground_facts(sc: Scenario, sat: SatCfg,
                      ivs: Dict[str, Tuple[List, List]],
                      time_data: List[dict],
                      window_registry: List[LinkWindowFact]) -> List[str]:
    A, S, G = sc.att_id, sat.id, sc.gs_id
    out: List[str] = []
    # linkCapable facts
    link_specs = [
        (A, S, "uplink",   QUAL_PHYS,  ivs["att_ul"][0]),
        (A, S, "uplink",   QUAL_FRAME, ivs["att_ul"][1]),
        (S, A, "downlink", QUAL_PHYS,  ivs["sat_dl"][0]),
        (S, A, "downlink", QUAL_FRAME, ivs["sat_dl"][1]),
    ]
    if sc.gs:
        link_specs += [
            (S, G, "downlink", QUAL_PHYS,  ivs["sat_gs"][0]),
            (S, G, "downlink", QUAL_FRAME, ivs["sat_gs"][1]),
            (A, G, "downlink", QUAL_PHYS,  ivs["att_gs"][0]),
            (A, G, "downlink", QUAL_FRAME, ivs["att_gs"][1]),
            (G, S, "uplink",   QUAL_PHYS,  ivs["gs_sat"][0]),
            (G, S, "uplink",   QUAL_FRAME, ivs["gs_sat"][1]),
        ]
    for frm, to, d, q, iv in link_specs:
        out += lw(frm, to, d, q, iv, window_registry)
        td = collect_time_data(frm, to, d, q, iv)
        if td:
            time_data.append(td)

    dl_frame = ivs["sat_dl"][1]
    ul_frame = ivs["att_ul"][1]
    out += make_link_precedes_facts(
        S, A, "downlink", QUAL_FRAME, dl_frame,
        A, S, "uplink",   QUAL_FRAME, ul_frame,
    )
    lp_td = collect_link_precedes_time_data(
        S, A, "downlink", QUAL_FRAME,
        A, S, "uplink",   QUAL_FRAME,
        dl_frame, ul_frame,
    )
    if lp_td:
        time_data.append(lp_td)

    return out

def make_rogue_facts(rogue: SatCfg, target: SatCfg, gs_id: Optional[str],
                     ivs: Dict[str, Tuple[List, List]],
                     time_data: List[dict],
                     window_registry: List[LinkWindowFact]) -> List[str]:
    R, T = rogue.id, target.id
    out: List[str] = []
    link_specs = [
        (R, T, "uplink",   QUAL_PHYS,  ivs["rogue_ul"][0]),
        (R, T, "uplink",   QUAL_FRAME, ivs["rogue_ul"][1]),
        (T, R, "downlink", QUAL_PHYS,  ivs["target_dl"][0]),
        (T, R, "downlink", QUAL_FRAME, ivs["target_dl"][1]),
    ]
    if gs_id:
        link_specs += [
            (R, gs_id, "downlink", QUAL_PHYS,  ivs["rogue_gs"][0]),
            (R, gs_id, "downlink", QUAL_FRAME, ivs["rogue_gs"][1]),
        ]
    for frm, to, d, q, iv in link_specs:
        out += lw(frm, to, d, q, iv, window_registry)
        td = collect_time_data(frm, to, d, q, iv)
        if td:
            time_data.append(td)

    dl_frame = ivs["target_dl"][1]
    ul_frame = ivs["rogue_ul"][1]
    out += make_link_precedes_facts(
        T, R, "downlink", QUAL_FRAME, dl_frame,
        R, T, "uplink",   QUAL_FRAME, ul_frame,
    )
    lp_td = collect_link_precedes_time_data(
        T, R, "downlink", QUAL_FRAME,
        R, T, "uplink",   QUAL_FRAME,
        dl_frame, ul_frame,
    )
    if lp_td:
        time_data.append(lp_td)

    return out

def make_isl_facts(sa: SatCfg, sb: SatCfg,
                   phys_ivs: List[Tuple[datetime, datetime]],
                   frame_ivs: List[Tuple[datetime, datetime]],
                   time_data: List[dict],
                   window_registry: List[LinkWindowFact]) -> List[str]:
    out: List[str] = []
    link_specs = [
        (sa.id, sb.id, "isl", QUAL_PHYS,  phys_ivs),
        (sb.id, sa.id, "isl", QUAL_PHYS,  phys_ivs),
        (sa.id, sb.id, "isl", QUAL_FRAME, frame_ivs),
        (sb.id, sa.id, "isl", QUAL_FRAME, frame_ivs),
    ]
    for frm, to, d, q, iv in link_specs:
        out += lw(frm, to, d, q, iv, window_registry)
        td = collect_time_data(frm, to, d, q, iv)
        if td:
            time_data.append(td)
    return out

def _spatial_grid_cell(pos, cell_size_km: float) -> Tuple[int, int, int]:
    return (
        math.floor(float(pos[0]) / cell_size_km),
        math.floor(float(pos[1]) / cell_size_km),
        math.floor(float(pos[2]) / cell_size_km),
    )

def _neighbor_grid_cells(cell: Tuple[int, int, int]) -> List[Tuple[int, int, int]]:
    cx, cy, cz = cell
    return [
        (cx + dx, cy + dy, cz + dz)
        for dx in (-1, 0, 1)
        for dy in (-1, 0, 1)
        for dz in (-1, 0, 1)
    ]

def _ordered_pair_key(a: str, b: str, sat_order: Dict[str, int]) -> Tuple[str, str]:
    return (a, b) if sat_order[a] <= sat_order[b] else (b, a)

def _source_uplink_satellite_ids(
    time_data: List[dict],
    source_id: str,
    satellite_ids: set[str],
) -> set[str]:
    out: set[str] = set()
    for item in time_data:
        if item.get("from") != source_id:
            continue
        if item.get("direction") != "uplink" or item.get("quality") != QUAL_PHYS:
            continue
        dst = item.get("to")
        if dst in satellite_ids and item.get("windows"):
            out.add(dst)
    return out

def materialize_isl_contacts(
    sc: Scenario,
    sky_sats: Dict[str, SatelliteOrbit],
    times: List[datetime],
    ts,
    asset_scope_records: Dict[str, AssetScopeRecord],
    contact_index: str,
    contact_inference: str,
    contact_hop_bound: Optional[int],
    contact_source: Optional[str],
    contact_target: Optional[str],
    time_data: List[dict],
    window_registry: List[LinkWindowFact],
    emit_orbital_contacts: bool = False,
    emit_legacy_isl_facts: bool = True,
    sat_position_cache: Optional[Dict[str, Any]] = None,
) -> Tuple[
    List[str],
    Dict[Tuple[str, str], List[Tuple[datetime, datetime]]],
    Dict[Tuple[str, str], List[Tuple[datetime, datetime]]],
    ContactIndexStats,
]:
    all_pairs = list(combinations(sc.sats, 2))
    sat_by_id = {sat.id: sat for sat in sc.sats}
    sat_order = {sat.id: idx for idx, sat in enumerate(sc.sats)}
    pair_has_boundary: Dict[Tuple[str, str], bool] = {}
    for sa, sb in all_pairs:
        pair_has_boundary[(sa.id, sb.id)] = any(
            asset_scope_records.get(s.id)
            and asset_scope_records[s.id].asset_scope == ASSET_SCOPE_BOUNDARY_ONLY
            for s in (sa, sb)
        )

    stats = ContactIndexStats(
        contact_index=contact_index,
        contact_inference=contact_inference,
        contact_hop_bound=contact_hop_bound,
        contact_source=contact_source,
        contact_target=contact_target,
        satellite_count=len(sc.sats),
        timestep_count=len(times),
        total_pair_count=len(all_pairs),
        pair_time_count=len(all_pairs) * len(times),
    )
    all_facts: List[str] = []
    isl_ivs_map_phys: Dict[Tuple[str, str], List[Tuple[datetime, datetime]]] = {}
    isl_ivs_map_frame: Dict[Tuple[str, str], List[Tuple[datetime, datetime]]] = {}
    oriented_orbital_edges: set[Tuple[str, str]] = set()
    source_intervals_by_sat: Dict[str, List[Tuple[datetime, datetime]]] = {}
    if not all_pairs:
        return all_facts, isl_ivs_map_phys, isl_ivs_map_frame, stats

    phys_times_by_pair: Dict[Tuple[str, str], List[datetime]] = {
        (sa.id, sb.id): [] for sa, sb in all_pairs
    }
    frame_times_by_pair: Dict[Tuple[str, str], List[datetime]] = {
        (sa.id, sb.id): [] for sa, sb in all_pairs
    }

    if contact_inference == "goal_directed":
        if contact_hop_bound is None or contact_hop_bound < 1:
            raise ValueError("--contact-hop-bound must be >= 1 when --contact-inference goal_directed")
        source_id = contact_source or sc.att_id
        target_id = contact_target
        if target_id is None:
            raise ValueError("--contact-target is required when --contact-inference goal_directed")
        if target_id not in sat_by_id:
            raise ValueError(f"--contact-target must be a satellite id. Got: {target_id}")

        sat_ids = set(sat_by_id)
        source_sat_ids = _source_uplink_satellite_ids(time_data, source_id, sat_ids)
        if emit_orbital_contacts and source_id not in sat_ids:
            t_sf_source = ts.from_datetimes(times)
            for sat_id in sorted(sat_ids, key=lambda sid: sat_order[sid]):
                intervals, _basis = _source_relay_geometry_intervals(
                    sc,
                    sky_sats,
                    times,
                    source_id,
                    sat_id,
                    ts,
                    t_sf_source,
                    sat_position_cache,
                )
                if intervals:
                    source_sat_ids.add(sat_id)
                    source_intervals_by_sat[sat_id] = intervals
        if source_id in sat_ids:
            source_dist: Dict[str, int] = {source_id: 0}
        else:
            source_dist = {sat_id: 1 for sat_id in source_sat_ids}
        target_dist: Dict[str, int] = {target_id: 0}

        print(
            f"\n[ISL]  {len(all_pairs)} possible pairs "
            f"(contact_inference=goal_directed, H={contact_hop_bound})"
        )
        print(
            f"[GOAL CONTACT] source={source_id} target={target_id} "
            f"source_satellite_seeds={len(source_sat_ids)}"
        )

        cell_size_km = sc.isl.max_km
        if cell_size_km <= 0:
            raise ValueError("isl_constraints.max_isl_range_km must be positive for goal_directed contact inference")

        positions_by_time = []
        if sat_position_cache is None:
            t_sf_all = ts.from_datetimes(times)
            sat_position_cache = _build_sat_position_cache(
                sky_sats,
                [sat.id for sat in sc.sats],
                t_sf_all,
            )
        for dt in times:
            time_idx = len(positions_by_time)
            positions = {
                sat.id: sat_position_cache[sat.id][:, time_idx]
                for sat in sc.sats
            }
            grid: Dict[Tuple[int, int, int], List[str]] = {}
            cell_by_sat: Dict[str, Tuple[int, int, int]] = {}
            for sat_id, pos in positions.items():
                cell = _spatial_grid_cell(pos, cell_size_km)
                cell_by_sat[sat_id] = cell
                grid.setdefault(cell, []).append(sat_id)
            stats.grid_cell_count_total += len(grid)
            stats.max_grid_cell_count = max(stats.max_grid_cell_count, len(grid))
            positions_by_time.append((dt, positions, grid, cell_by_sat))

        checked_pair_times: set[Tuple[Tuple[str, str], int]] = set()
        pair_time_ok: Dict[Tuple[Tuple[str, str], int], bool] = {}
        checked_pair_keys: set[Tuple[str, str]] = set()
        contact_pair_seen: set[Tuple[str, str]] = set()

        def pair_contact_at_time(
            key: Tuple[str, str],
            time_idx: int,
            dt: datetime,
            positions: Dict[str, Any],
        ) -> bool:
            token = (key, time_idx)
            if token in checked_pair_times:
                return pair_time_ok.get(token, False)
            checked_pair_times.add(token)
            checked_pair_keys.add(key)
            a, b = key
            stats.exact_distance_check_count += 1
            dist = sat_sat_dist_km_vec(positions[a], positions[b])
            if dist > sc.isl.max_km:
                pair_time_ok[token] = False
                return False
            if sc.isl.check_los:
                stats.los_check_count += 1
                if not sat_sat_los_clear_vec(positions[a], positions[b]):
                    pair_time_ok[token] = False
                    return False
            phys_ok, _ = eval_isl_link(sat_by_id[a], sat_by_id[b], dist)
            if phys_ok:
                contact_pair_seen.add(key)
                pair_time_ok[token] = True
                return True
            pair_time_ok[token] = False
            return False

        def expand_frontier(distances: Dict[str, int], max_depth: int) -> None:
            depth = 0
            while depth < max_depth:
                frontier = {sat_id for sat_id, d in distances.items() if d == depth}
                if not frontier:
                    depth += 1
                    continue
                newly_reached: set[str] = set()
                for time_idx, (dt, positions, grid, cell_by_sat) in enumerate(positions_by_time):
                    candidate_pairs: set[Tuple[str, str]] = set()
                    for sat_id in frontier:
                        cell = cell_by_sat[sat_id]
                        for neighbor in _neighbor_grid_cells(cell):
                            for other_id in grid.get(neighbor, []):
                                if other_id == sat_id:
                                    continue
                                candidate_pairs.add(_ordered_pair_key(sat_id, other_id, sat_order))
                    stats.max_timestep_candidate_pairs = max(
                        stats.max_timestep_candidate_pairs,
                        len(candidate_pairs),
                    )
                    for key in sorted(candidate_pairs, key=lambda p: (sat_order[p[0]], sat_order[p[1]])):
                        if not pair_contact_at_time(key, time_idx, dt, positions):
                            continue
                        a, b = key
                        if a in frontier and b not in distances:
                            newly_reached.add(b)
                        if b in frontier and a not in distances:
                            newly_reached.add(a)
                for sat_id in newly_reached:
                    distances.setdefault(sat_id, depth + 1)
                depth += 1

        def eval_relevant_pair_all_times(key: Tuple[str, str]) -> Tuple[List[datetime], List[datetime]]:
            a, b = key
            phys_times: List[datetime] = []
            frame_times: List[datetime] = []
            sa, sb = sat_by_id[a], sat_by_id[b]
            for _time_idx, (dt, positions, _grid, _cell_by_sat) in enumerate(positions_by_time):
                stats.exact_distance_check_count += 1
                dist = sat_sat_dist_km_vec(positions[a], positions[b])
                if dist > sc.isl.max_km:
                    continue
                if sc.isl.check_los:
                    stats.los_check_count += 1
                    if not sat_sat_los_clear_vec(positions[a], positions[b]):
                        continue
                phys_ok, frame_ok = eval_isl_link(sa, sb, dist)
                if pair_has_boundary[key]:
                    frame_ok = False
                if phys_ok:
                    phys_times.append(dt)
                if frame_ok:
                    frame_times.append(dt)
            return phys_times, frame_times

        expand_frontier(source_dist, contact_hop_bound)
        expand_frontier(target_dist, contact_hop_bound)

        relevant_pair_keys: List[Tuple[str, str]] = []
        for key in sorted(contact_pair_seen, key=lambda p: (sat_order[p[0]], sat_order[p[1]])):
            a, b = key
            da = source_dist.get(a)
            db = source_dist.get(b)
            ta = target_dist.get(a)
            tb = target_dist.get(b)
            relevant = (
                da is not None and tb is not None and da + 1 + tb <= contact_hop_bound
            ) or (
                db is not None and ta is not None and db + 1 + ta <= contact_hop_bound
            )
            if relevant:
                relevant_pair_keys.append(key)

        for key in relevant_pair_keys:
            phys_times, frame_times = eval_relevant_pair_all_times(key)
            if not phys_times:
                continue
            phys_times_by_pair[key].extend(phys_times)
            frame_times_by_pair[key].extend(frame_times)
            stats.accepted_phys_timestep_count += len(phys_times)
            stats.accepted_frame_timestep_count += len(frame_times)

        if emit_orbital_contacts:
            directed_interval_edges: Dict[Tuple[str, str], List[Tuple[datetime, datetime]]] = {}
            for sat_id, intervals in source_intervals_by_sat.items():
                directed_interval_edges[(source_id, sat_id)] = intervals
            for key in relevant_pair_keys:
                if not phys_times_by_pair[key]:
                    continue
                a, b = key
                da = source_dist.get(a)
                db = source_dist.get(b)
                ta = target_dist.get(a)
                tb = target_dist.get(b)
                phys_ivs = build_intervals(phys_times_by_pair[key], sc.time.step_s)
                if da is not None and tb is not None and da + 1 + tb <= contact_hop_bound:
                    if a != target_id and b != source_id:
                        directed_interval_edges[(a, b)] = phys_ivs
                if db is not None and ta is not None and db + 1 + ta <= contact_hop_bound:
                    if b != target_id and a != source_id:
                        directed_interval_edges[(b, a)] = phys_ivs
            oriented_orbital_edges = _temporal_prune_orbital_edges(
                directed_interval_edges,
                source_id,
                target_id,
                contact_hop_bound,
                sc.time.start,
                sc.time.step_s,
            )
            print(
                f"[TEMPORAL PRUNE] orbitalContact edges {len(directed_interval_edges)} -> "
                f"{len(oriented_orbital_edges)}"
            )

        relevant_pair_count = len(relevant_pair_keys)
        stats.candidate_pair_count = len(checked_pair_keys)
        stats.max_timestep_candidate_pairs = relevant_pair_count
        print(
            f"[GOAL CONTACT] evaluated_pairs={len(checked_pair_keys)} "
            f"relevant_pairs={relevant_pair_count} "
            f"source_reached={len(source_dist)} target_reaching={len(target_dist)}"
        )
    elif contact_index == "all_pairs":
        print(f"\n[ISL]  {len(all_pairs)} pairs (contact_index=all_pairs)")
        for sa, sb in all_pairs:
            sky_a, sky_b = sky_sats[sa.id], sky_sats[sb.id]
            key = (sa.id, sb.id)
            for dt in times:
                t_sf = ts.from_datetime(dt)
                dist = sat_sat_dist_km(sky_a, sky_b, t_sf)
                stats.exact_distance_check_count += 1
                los = True
                if sc.isl.check_los:
                    los = sat_sat_los_clear(sky_a, sky_b, t_sf)
                    stats.los_check_count += 1
                if dist <= sc.isl.max_km and los:
                    phys_ok, frame_ok = eval_isl_link(sa, sb, dist)
                    if pair_has_boundary[key]:
                        frame_ok = False
                    if phys_ok:
                        phys_times_by_pair[key].append(dt)
                        stats.accepted_phys_timestep_count += 1
                    if frame_ok:
                        frame_times_by_pair[key].append(dt)
                        stats.accepted_frame_timestep_count += 1
    elif contact_index == "spatial_grid":
        print(f"\n[ISL]  {len(all_pairs)} pairs (contact_index=spatial_grid)")
        cell_size_km = sc.isl.max_km
        if cell_size_km <= 0:
            raise ValueError("isl_constraints.max_isl_range_km must be positive for spatial_grid contact index")
        for dt in times:
            t_sf = ts.from_datetime(dt)
            positions = {
                sat.id: sat_pos_vec_km(sky_sats[sat.id], t_sf)
                for sat in sc.sats
            }
            grid: Dict[Tuple[int, int, int], List[str]] = {}
            for sat_id, pos in positions.items():
                cell = _spatial_grid_cell(pos, cell_size_km)
                grid.setdefault(cell, []).append(sat_id)
            stats.grid_cell_count_total += len(grid)
            stats.max_grid_cell_count = max(stats.max_grid_cell_count, len(grid))

            candidate_pairs: set[Tuple[str, str]] = set()
            for cell, sat_ids in grid.items():
                for neighbor in _neighbor_grid_cells(cell):
                    for a in sat_ids:
                        for b in grid.get(neighbor, []):
                            if a == b:
                                continue
                            candidate_pairs.add(_ordered_pair_key(a, b, sat_order))
            stats.candidate_pair_count += len(candidate_pairs)
            stats.max_timestep_candidate_pairs = max(
                stats.max_timestep_candidate_pairs,
                len(candidate_pairs),
            )

            for key in sorted(candidate_pairs, key=lambda p: (sat_order[p[0]], sat_order[p[1]])):
                a, b = key
                stats.exact_distance_check_count += 1
                dist = sat_sat_dist_km_vec(positions[a], positions[b])
                if dist > sc.isl.max_km:
                    continue
                if sc.isl.check_los:
                    stats.los_check_count += 1
                    if not sat_sat_los_clear_vec(positions[a], positions[b]):
                        continue
                sa, sb = sat_by_id[a], sat_by_id[b]
                phys_ok, frame_ok = eval_isl_link(sa, sb, dist)
                if pair_has_boundary[key]:
                    frame_ok = False
                if phys_ok:
                    phys_times_by_pair[key].append(dt)
                    stats.accepted_phys_timestep_count += 1
                if frame_ok:
                    frame_times_by_pair[key].append(dt)
                    stats.accepted_frame_timestep_count += 1
    else:
        raise ValueError(f"Unknown contact index: {contact_index}")

    stats.accepted_contact_pair_count = sum(
        1 for times_for_pair in phys_times_by_pair.values() if times_for_pair
    )

    if contact_inference == "goal_directed":
        pairs_to_emit = [
            (sat_by_id[a], sat_by_id[b])
            for a, b in sorted(
                (
                    key
                    for key in phys_times_by_pair.keys()
                    if phys_times_by_pair[key] or frame_times_by_pair[key]
                ),
                key=lambda p: (sat_order[p[0]], sat_order[p[1]]),
            )
        ]
    else:
        pairs_to_emit = all_pairs

    for sa, sb in pairs_to_emit:
        key = (sa.id, sb.id)
        phys_ivs = build_intervals(phys_times_by_pair[key], sc.time.step_s)
        frame_ivs = build_intervals(frame_times_by_pair[key], sc.time.step_s)
        tag = f"[rogue]" if (sa.is_rogue or sb.is_rogue) else ""
        if contact_index == "all_pairs" or phys_ivs or frame_ivs:
            print(f"    {sa.id}<->{sb.id} {tag}: "
                  f"phys={len(phys_times_by_pair[key]):5d}steps/{len(phys_ivs)}ivs  "
                  f"frame={len(frame_times_by_pair[key]):5d}steps/{len(frame_ivs)}ivs")
        if emit_legacy_isl_facts:
            all_facts += make_isl_facts(sa, sb, phys_ivs, frame_ivs, time_data, window_registry)
        if emit_orbital_contacts and contact_inference != "goal_directed" and phys_ivs:
            oriented_orbital_edges.add((sa.id, sb.id))
            oriented_orbital_edges.add((sb.id, sa.id))
        # Store only concrete windows. Empty interval lists cannot produce
        # temporal facts, and keeping them makes later hop-order checks scan
        # large numbers of impossible pairs.
        if emit_legacy_isl_facts and phys_ivs:
            isl_ivs_map_phys[(sa.id, sb.id)] = phys_ivs
            isl_ivs_map_phys[(sb.id, sa.id)] = phys_ivs
        if emit_legacy_isl_facts and frame_ivs:
            isl_ivs_map_frame[(sa.id, sb.id)] = frame_ivs
            isl_ivs_map_frame[(sb.id, sa.id)] = frame_ivs

    if emit_orbital_contacts and oriented_orbital_edges:
        all_facts += [
            f"orbitalContact({src}, {dst})."
            for src, dst in sorted(oriented_orbital_edges, key=lambda edge: (
                -1 if edge[0] == (contact_source or sc.att_id) else sat_order.get(edge[0], 10**9),
                sat_order.get(edge[1], 10**9),
            ))
        ]
        print(f"[ORBITAL CONTACT] emitted {len(oriented_orbital_edges)} hop-level orbitalContact facts")

    print(
        f"[ISL INDEX] candidate_pairs={stats.candidate_pair_count} "
        f"exact_distance_checks={stats.exact_distance_check_count} "
        f"los_checks={stats.los_check_count} "
        f"accepted_pairs={stats.accepted_contact_pair_count}"
    )
    return all_facts, isl_ivs_map_phys, isl_ivs_map_frame, stats

__all__ = [name for name in globals() if not name.startswith("__")]
