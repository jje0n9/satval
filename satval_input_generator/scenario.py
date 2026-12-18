# SatVAL scenario loading.
from __future__ import annotations

from pathlib import Path
from typing import Any, Optional, List, Dict


from .constants import *
from .models import *
from .utils import *
from .antenna import parse_antenna, validate_antennas

def parse_att(a: dict) -> AttCfg:
    loc = a.get("location", {}) or {}
    con = a.get("constraints", {}) or {}
    rf  = a.get("rf", {}) or {}
    up  = rf.get("uplink_tx", {}) or {}
    dn  = rf.get("downlink_rx", {}) or {}
    tx  = rf.get("downlink_tx", {}) or {}
    return AttCfg(
        antenna=parse_antenna(rf.get("antenna")),
        id=safe_atom(a["id"], "att.id"),
        lat=float_opt(loc.get("lat_deg"), "att.lat"),
        lon=float_opt(loc.get("lon_deg"), "att.lon"),
        alt_m=float_opt(loc.get("alt_m"), "att.alt_m"),
        min_elev_att=float(con.get("min_elev_att_to_sat_deg") or 0.0),
        min_elev_gs=float(con.get("min_elev_gs_to_sat_deg") or 0.0),
        ul_tx_freq=safe_atom_opt(up.get("freq"), "att.ul_tx.freq"),
        ul_tx_pw=float_opt(up.get("power_w"), "att.ul_tx.pw"),
        ul_tx_gain=float_opt(up.get("antenna_gain_dbi"), "att.ul_tx.gain"),
        ul_tx_bw=float_opt(up.get("bandwidth_hz"), "att.ul_tx.bw"),
        ul_tx_mod=safe_atom_opt(up.get("modulation"), "att.ul_tx.mod"),
        ul_tx_wf=safe_atom_opt(up.get("waveform"), "att.ul_tx.wf"),
        dl_rx_freq=safe_atom_opt(dn.get("freq"), "att.dl_rx.freq"),
        dl_rx_gain=float_opt(dn.get("antenna_gain_dbi"), "att.dl_rx.gain"),
        dl_rx_bw=float_opt(dn.get("bandwidth_hz"), "att.dl_rx.bw"),
        dl_rx_nf=float_opt(dn.get("noise_figure_db"), "att.dl_rx.nf"),
        dl_rx_snr=float_opt(dn.get("required_snr_db"), "att.dl_rx.snr"),
        dl_rx_cn0=float_opt(dn.get("required_cn0_dbhz"), "att.dl_rx.cn0"),
        dl_rx_mod=safe_atom_opt(dn.get("modulation"), "att.dl_rx.mod"),
        dl_rx_wf=safe_atom_opt(dn.get("waveform"), "att.dl_rx.wf"),
        dl_tx_freq=safe_atom_opt(tx.get("freq"), "att.dl_tx.freq"),
        dl_tx_pw=float_opt(tx.get("power_w"), "att.dl_tx.pw"),
        dl_tx_gain=float_opt(tx.get("antenna_gain_dbi"), "att.dl_tx.gain"),
        dl_tx_bw=float_opt(tx.get("bandwidth_hz"), "att.dl_tx.bw"),
        dl_tx_mod=safe_atom_opt(tx.get("modulation"), "att.dl_tx.mod"),
        dl_tx_wf=safe_atom_opt(tx.get("waveform"), "att.dl_tx.wf"),
    )

def parse_sat(s: dict) -> SatCfg:
    rf  = s.get("rf", {}) or {}
    ur  = rf.get("uplink_rx", {}) or {}
    dt  = rf.get("downlink_tx", {}) or {}
    utx = rf.get("uplink_tx", {}) or {}
    orbit = s.get("orbit", {}) or {}
    if not isinstance(orbit, dict):
        raise ValueError("sat.orbit must be a mapping")
    tle = nested(s, "orbit.tle", {}) or {}
    modeling = s.get("modeling", {}) or {}
    if not isinstance(modeling, dict):
        raise ValueError("sat.modeling must be a mapping")
    role_raw = str(s.get("role", ROLE_NORMAL)).strip().lower()
    role = ROLE_ATTACKER if role_raw == ROLE_ATTACKER else ROLE_NORMAL
    return SatCfg(
        antenna=parse_antenna(rf.get("antenna"), satellite=True),
        id=safe_atom(s["id"], "sat.id"),
        role=role,
        # uplink rx
        ul_rx_freq=safe_atom_opt(rf.get("uplink_freq"), "sat.uplink_freq"),
        ul_rx_gain=float_opt(ur.get("antenna_gain_dbi"), "sat.ul_rx.gain"),
        ul_rx_bw=float_opt(ur.get("bandwidth_hz"), "sat.ul_rx.bw"),
        ul_rx_nf=float_opt(ur.get("noise_figure_db"), "sat.ul_rx.nf"),
        ul_rx_snr=float_opt(ur.get("required_snr_db"), "sat.ul_rx.snr"),
        ul_rx_cn0=float_opt(ur.get("required_cn0_dbhz"), "sat.ul_rx.cn0"),
        ul_rx_mods=atoms_opt(ur.get("modulations"), "sat.ul_rx.mods"),
        ul_rx_wfs=atoms_opt(ur.get("waveforms"), "sat.ul_rx.wfs"),
        # downlink tx
        dl_tx_freq=safe_atom_opt(rf.get("downlink_freq"), "sat.downlink_freq"),
        dl_tx_pw=float_opt(dt.get("power_w"), "sat.dl_tx.pw"),
        dl_tx_gain=float_opt(dt.get("antenna_gain_dbi"), "sat.dl_tx.gain"),
        dl_tx_bw=float_opt(dt.get("bandwidth_hz"), "sat.dl_tx.bw"),
        dl_tx_mods=atoms_opt(dt.get("modulations"), "sat.dl_tx.mods"),
        dl_tx_wfs=atoms_opt(dt.get("waveforms"), "sat.dl_tx.wfs"),

        ul_tx_freq=safe_atom_opt(utx.get("freq"), "sat.ul_tx.freq"),
        ul_tx_pw=float_opt(utx.get("power_w"), "sat.ul_tx.pw"),
        ul_tx_gain=float_opt(utx.get("antenna_gain_dbi"), "sat.ul_tx.gain"),
        ul_tx_bw=float_opt(utx.get("bandwidth_hz"), "sat.ul_tx.bw"),
        ul_tx_mod=safe_atom_opt(utx.get("modulation"), "sat.ul_tx.mod"),
        ul_tx_wf=safe_atom_opt(utx.get("waveform"), "sat.ul_tx.wf"),
        trust_domain=safe_atom_opt(s.get("trust_domain"), "sat.trust_domain"),
        isl_frame_class=safe_atom_opt(nested(s, "isl.frame_class"), "sat.isl.frame_class"),
        isl_protocol=safe_atom_opt(nested(s, "isl.protocol"), "sat.isl.protocol"),
        isl_auth_domain=safe_atom_opt(nested(s, "isl.auth_domain"), "sat.isl.auth_domain"),
        crosslink_role=safe_atom_opt(nested(s, "isl.role"), "sat.isl.role"),
        rf_component=None,
        tle_name=str(tle.get("name", "Unknown")),
        tle_l1=str(tle.get("line1", "")),
        tle_l2=str(tle.get("line2", "")),
        asset_scope=_asset_scope_opt(
            modeling.get("asset_scope"),
            "sat.modeling.asset_scope",
        ),
        modeling_role=safe_atom_opt(
            modeling.get("role"),
            "sat.modeling.role",
        ),
    )

def parse_satellite_collection(data: Any, field: str = "satellite") -> List[SatCfg]:
    if isinstance(data, list):
        return [parse_sat(item) for item in data]
    if not isinstance(data, dict):
        raise ValueError(f"{field} must be a satellite mapping or a list of satellite mappings")
    if "satellites" in data:
        sats = data["satellites"]
        if not isinstance(sats, list):
            raise ValueError(f"{field}.satellites must be a list")
        return [parse_sat(item) for item in sats]
    return [parse_sat(data)]

def parse_satellite_file(path: Path, field: str = "satellite file") -> List[SatCfg]:
    docs = load_yaml_documents(path)
    if len(docs) == 1:
        return parse_satellite_collection(docs[0], field)
    sats: List[SatCfg] = []
    for i, doc in enumerate(docs):
        sats.extend(parse_satellite_collection(doc, f"{field} document {i + 1}"))
    return sats

def parse_gs(g: dict) -> GSCfg:
    loc = g.get("location", {}) or {}
    rf  = g.get("rf", {}) or {}
    up  = rf.get("uplink_tx", {}) or {}
    dn  = rf.get("downlink_rx", {}) or {}
    up_mods = atoms_opt(up.get("modulations", up.get("modulation")), "gs.ul_tx.mods")
    up_wfs  = atoms_opt(up.get("waveforms",  up.get("waveform")),   "gs.ul_tx.wfs")
    dn_mods = atoms_opt(dn.get("modulations", dn.get("modulation")), "gs.dl_rx.mods")
    dn_wfs  = atoms_opt(dn.get("waveforms",  dn.get("waveform")),   "gs.dl_rx.wfs")
    return GSCfg(
        antenna=parse_antenna(rf.get("antenna")),
        id=safe_atom(g["id"], "gs.id"),
        lat=float_opt(loc.get("lat_deg"), "gs.lat"),
        lon=float_opt(loc.get("lon_deg"), "gs.lon"),
        alt_m=float_opt(loc.get("alt_m"), "gs.alt") or 0.0,
        ul_tx_freq=safe_atom_opt(up.get("freq"), "gs.ul_tx.freq"),
        ul_tx_pw=float_opt(up.get("power_w"), "gs.ul_tx.pw"),
        ul_tx_gain=float_opt(up.get("antenna_gain_dbi"), "gs.ul_tx.gain"),
        ul_tx_bw=float_opt(up.get("bandwidth_hz"), "gs.ul_tx.bw"),
        ul_tx_mod=up_mods[0] if up_mods else None,
        ul_tx_wf=up_wfs[0] if up_wfs else None,
        dl_rx_gain=float_opt(dn.get("antenna_gain_dbi"), "gs.dl_rx.gain"),
        dl_rx_bw=float_opt(dn.get("bandwidth_hz"), "gs.dl_rx.bw"),
        dl_rx_nf=float_opt(dn.get("noise_figure_db"), "gs.dl_rx.nf"),
        dl_rx_snr=float_opt(dn.get("required_snr_db"), "gs.dl_rx.snr"),
        dl_rx_cn0=float_opt(dn.get("required_cn0_dbhz"), "gs.dl_rx.cn0"),
        dl_rx_mods=dn_mods,
        dl_rx_wfs=dn_wfs,
    )

def load_scenario(path: Path) -> Scenario:
    base = path.parent
    data = load_yaml(path)

    if "mulval_alias" in data:
        print("[WARN] mulval_alias is deprecated. Use entity IDs directly in static.p.")

    tc    = data["time"]
    start = parse_utc(tc["start_utc"])
    end   = parse_utc(tc["end_utc"])
    if not start or not end:
        raise ValueError("start/end_utc required")

    freq_map = {
        safe_atom(str(k), "freq"): float(v)
        for k, v in data.get("frequency_map", {}).items()
    }

    rfc     = data.get("rf_constraints", {}) or {}
    isl_raw = data.get("isl_constraints", {}) or {}
    gs_attack_raw = rfc.get("ground_station_attack", {}) or {}
    if not isinstance(gs_attack_raw, dict):
        raise ValueError("rf_constraints.ground_station_attack must be a mapping")

    gs_sidelobe_loss = gs_attack_raw.get("sidelobe_loss_db", rfc.get("gs_sidelobe_loss_db"))
    gs_attack_max_range = gs_attack_raw.get("max_range_km", rfc.get("gs_att_max_range_km"))
    gs_require_visibility = gs_attack_raw.get(
        "require_satellite_visibility_gate",
        rfc.get("require_both_los_for_gs_att_links", True),
    )
    isl_max_range = isl_raw.get("max_range_km", isl_raw.get("max_isl_range_km"))

    inc = data.get("include")
    if inc:
        att_cfg = parse_att(load_yaml(base / inc["attacker"]))
        sat_paths = inc.get("satellites", [])
        if isinstance(sat_paths, str):
            sat_paths = [sat_paths]
        sats = []
        for p in sat_paths:
            sats.extend(parse_satellite_file(base / p, f"include.satellites[{p}]"))
        gsp    = inc.get("ground_station")
        gs_cfg = parse_gs(load_yaml(base / gsp)) if gsp else None
    else:
        ent     = data.get("entities", {})
        att_cfg = parse_att(ent["attacker"])
        sats    = parse_satellite_collection(ent["satellite"], "entities.satellite")
        g       = ent.get("ground_station")
        gs_cfg  = parse_gs(g) if isinstance(g, dict) else None

    if not sats:
        raise ValueError("At least one satellite required")

    validate_antennas([att_cfg, *sats, *([gs_cfg] if gs_cfg else [])])

    return Scenario(
        time=TimeConfig(start=start, end=end,
                        step_s=int(tc.get("step_seconds", 10))),
        freq_map=freq_map,
        att=att_cfg, gs=gs_cfg, sats=sats,
        sidelobe_db=float_opt(gs_sidelobe_loss,
                              "rf_constraints.ground_station_attack.sidelobe_loss_db") or 30.0,
        gs_att_max_km=float_opt(gs_attack_max_range, "rf_constraints.ground_station_attack.max_range_km"),
        require_both=_bool_opt(gs_require_visibility, True),
        isl=ISLCfg(
            max_km=float(isl_max_range) if isl_max_range is not None else 5000.0,
            check_los=bool(isl_raw.get("check_earth_los") if isl_raw.get("check_earth_los") is not None else True),
        ),
    )

def fhz(sc: Scenario, atom: Optional[str]) -> Optional[float]:
    if atom is None:
        return None
    if atom not in sc.freq_map:
        raise KeyError(f"freq {atom!r} not in frequency_map")
    return float(sc.freq_map[atom])

__all__ = [name for name in globals() if not name.startswith("__")]
