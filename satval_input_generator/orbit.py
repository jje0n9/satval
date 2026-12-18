# SatVAL orbit utilities.
from __future__ import annotations

import math
from datetime import datetime, timedelta
from typing import Any, Optional, List, Dict, Tuple

from .orbit_engine import SatelliteOrbit

from .constants import *
from .models import *
from .utils import *
from .temporal import *

def ground_dist_km(la1: float, lo1: float, la2: float, lo2: float) -> float:
    R = 6371.0
    la1, lo1, la2, lo2 = map(math.radians, [la1, lo1, la2, lo2])
    a = (math.sin((la2-la1)/2)**2
         + math.cos(la1)*math.cos(la2)*math.sin((lo2-lo1)/2)**2)
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))

def watt_to_dbm(w: float) -> float:
    return -float("inf") if w <= 0 else 10.0 * math.log10(w * 1000.0)

def resolve_snr(snr: Optional[float], cn0: Optional[float],
                bw: Optional[float]) -> Optional[float]:
    if snr is not None:
        return snr
    if cn0 is None:
        return None
    if not bw or bw <= 0:
        raise ValueError("bandwidth required for CN0/SNR conversion")
    return cn0 - 10.0 * math.log10(bw)

def fspl_db(freq_hz: float, dist_km: float) -> float:
    dist_km = max(dist_km, 0.001)
    wl = 3e8 / freq_hz
    return 20.0 * math.log10(4.0 * math.pi * dist_km * 1000.0 / wl)

def sensitivity_dbm(bw: float, nf: float, snr: float) -> float:
    return -174.0 + 10.0 * math.log10(bw) + nf + snr

def rx_power_dbm(tx_w: float, tx_g: float, rx_g: float,
                 freq: float, dist_km: float) -> float:
    return watt_to_dbm(tx_w) + tx_g + rx_g - fspl_db(freq, dist_km)

def band_overlap(c1: Optional[float], bw1: Optional[float],
                 c2: Optional[float], bw2: Optional[float]) -> bool:
    if c1 is None or c2 is None:
        return False
    if bw1 is None or bw2 is None:
        return abs(c1 - c2) < 1e-6
    if bw1 <= 0 or bw2 <= 0:
        return False
    return (c1 - bw1/2 <= c2 + bw2/2) and (c2 - bw2/2 <= c1 + bw1/2)

def sat_inertial_km(sky: SatelliteOrbit, t) -> Tuple[float, float, float]:
    """GCRF coordinates, not ECEF. Distances remain in kilometers."""
    xyz = sky.position_km(t)
    return float(xyz[0]), float(xyz[1]), float(xyz[2])

def sat_pos_vec_km(sky: SatelliteOrbit, t):
    import numpy as np
    xyz = sky.position_km(t)
    return np.array([float(xyz[0]), float(xyz[1]), float(xyz[2])])

def sat_sat_dist_km(a: SatelliteOrbit, b: SatelliteOrbit, t) -> float:
    import numpy as np
    return float(np.linalg.norm(
        np.array(sat_inertial_km(a, t)) - np.array(sat_inertial_km(b, t))
    ))

def sat_sat_los_clear(a: SatelliteOrbit, b: SatelliteOrbit, t,
                      R: float = 6371.0) -> bool:
    import numpy as np
    pa = np.array(sat_inertial_km(a, t))
    v  = np.array(sat_inertial_km(b, t)) - pa
    vsq = float(np.dot(v, v))
    if vsq == 0:
        return True
    tp = max(0.0, min(1.0, float(-np.dot(pa, v) / vsq)))
    return float(np.linalg.norm(pa + tp * v)) >= R

def sat_sat_dist_km_vec(pa, pb) -> float:
    import numpy as np
    return float(np.linalg.norm(pa - pb))

def sat_sat_los_clear_vec(pa, pb, R: float = 6371.0) -> bool:
    """Vector equivalent of sat_sat_los_clear()."""
    import numpy as np
    v = pb - pa
    vsq = float(np.dot(v, v))
    if vsq == 0:
        return True
    tp = max(0.0, min(1.0, float(-np.dot(pa, v) / vsq)))
    return float(np.linalg.norm(pa + tp * v)) >= R

def _intervals_from_mask(times: List[datetime],
                         ok_mask,
                         step_s: int) -> List[Tuple[datetime, datetime]]:
    return build_intervals(
        [dt for dt, ok in zip(times, ok_mask) if bool(ok)],
        step_s,
    )

def _sat_positions_array_km(sky: SatelliteOrbit, t_sf):
    import numpy as np
    return sky.positions_km(t_sf)

def _sat_sat_physical_intervals_from_arrays(
    sc: "Scenario",
    times: List[datetime],
    pa,
    pb,
) -> List[Tuple[datetime, datetime]]:
    import numpy as np
    diff = pb - pa
    dist = np.linalg.norm(diff, axis=0)
    ok = dist <= sc.isl.max_km
    if sc.isl.check_los:
        vsq = np.einsum("ij,ij->j", diff, diff)
        dot = np.einsum("ij,ij->j", pa, diff)
        tp = np.zeros_like(vsq, dtype=float)
        nonzero = vsq != 0
        tp[nonzero] = np.clip(-dot[nonzero] / vsq[nonzero], 0.0, 1.0)
        closest = pa + diff * tp
        los = np.linalg.norm(closest, axis=0) >= 6371.0
        ok = ok & (los | ~nonzero)
    return _intervals_from_mask(times, ok, sc.time.step_s)

def _build_sat_position_cache(
    sky_sats: Dict[str, SatelliteOrbit],
    sat_ids: List[str],
    t_sf,
) -> Dict[str, Any]:
    return {
        sat_id: _sat_positions_array_km(sky_sats[sat_id], t_sf)
        for sat_id in sat_ids
        if sat_id in sky_sats
    }

def _temporal_prune_orbital_edges(
    edge_intervals: Dict[Tuple[str, str], List[Tuple[datetime, datetime]]],
    source_id: str,
    target_id: str,
    max_hops: int,
    period_start: datetime,
    step_s: int,
) -> set[Tuple[str, str]]:
    """Keep only edges that participate in a time-ordered source-target path.

    This keeps the MulVAL-facing predicate as orbitalContact/2 while applying the
    satellite-domain temporal ordering before graph generation.
    """
    if max_hops < 1:
        return set()

    sorted_edges = {
        edge: sorted(intervals, key=lambda iv: (iv[0], iv[1]))
        for edge, intervals in edge_intervals.items()
        if intervals
    }
    if not sorted_edges:
        return set()

    start_time = period_start - timedelta(seconds=step_s)
    step = timedelta(seconds=step_s)

    adjacency: Dict[str, List[Tuple[str, List[Tuple[datetime, datetime]]]]] = {}
    for (src, dst), intervals in sorted_edges.items():
        adjacency.setdefault(src, []).append((dst, intervals))
    for src in adjacency:
        adjacency[src].sort(key=lambda item: item[0])

    def first_feasible_arrival(
        intervals: List[Tuple[datetime, datetime]],
        arrival: datetime,
    ) -> Optional[datetime]:
        best: Optional[datetime] = None
        for _start, end in intervals:
            effective_end = end + step
            if arrival > effective_end:
                continue
            candidate = max(arrival, end)
            if best is None or candidate < best:
                best = candidate
        return best

    kept: set[Tuple[str, str]] = set()
    stack: List[Tuple[str, int, datetime, Tuple[Tuple[str, str], ...], Tuple[str, ...]]] = [
        (source_id, 0, start_time, tuple(), (source_id,))
    ]

    while stack:
        node, depth, arrival, path_edges, path_nodes = stack.pop()
        if depth >= max_hops:
            continue
        for dst, intervals in adjacency.get(node, []):
            # Waiting in-place is allowed by carrying arrival time forward, so
            # revisiting a node cannot create a new simple source-target path.
            if dst in path_nodes and dst != target_id:
                continue
            next_arrival = first_feasible_arrival(intervals, arrival)
            if next_arrival is None:
                continue
            edge = (node, dst)
            next_edges = path_edges + (edge,)
            if dst == target_id:
                kept.update(next_edges)
                continue
            if depth + 1 < max_hops:
                stack.append((dst, depth + 1, next_arrival, next_edges, path_nodes + (dst,)))

    return kept

def sat_gs_dist_km(sky: SatelliteOrbit, gs_tp, t) -> float:
    return sky.look_angles(gs_tp, t).range_km

def eval_isl_link(sa: SatCfg, sb: SatCfg, dist_km: float) -> Tuple[bool, bool]:
    """Evaluate ISL physical contact and optional detailed-frame compatibility.

    The caller has already checked range and LoS.  Frame compatibility uses
    scenario-provided protocol/profile metadata and is only suitable for assets
    modeled in detail. Boundary-only satellites use physical ISL
    witnesses instead, because public TLE/FCC data does not expose protocol,
    trust-domain, or crosslink-key metadata.
    """
    phys = True

    same_frame = (
        sa.isl_frame_class is not None
        and sa.isl_frame_class == sb.isl_frame_class
    )
    same_protocol = (
        sa.isl_protocol is not None
        and sa.isl_protocol == sb.isl_protocol
    )
    same_trust_domain = (
        sa.trust_domain is not None
        and sa.trust_domain == sb.trust_domain
    )
    same_auth_domain = (
        sa.isl_auth_domain is not None
        and sa.isl_auth_domain == sb.isl_auth_domain
    )
    src_can_forward = sa.crosslink_role in {"relay", "router", "gateway"}
    dst_accepts_isl = sb.crosslink_role in {"relay", "router", "gateway", "endpoint"}
    frame = (
        phys
        and same_frame
        and same_protocol
        and same_trust_domain
        and same_auth_domain
        and src_can_forward
        and dst_accepts_isl
    )

    return (phys, frame)

__all__ = [name for name in globals() if not name.startswith("__")]
