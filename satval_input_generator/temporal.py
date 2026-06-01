# SatVAL temporal contact modeling.
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional, List, Dict, Tuple

from .constants import *
from .models import *
from .utils import *

def check_link_precedes(
    ivs_a: List[Tuple[datetime, datetime]],
    ivs_b: List[Tuple[datetime, datetime]],
) -> bool:
    if not ivs_a or not ivs_b:
        return False
    for _, end_a in ivs_a:
        for start_b, _ in ivs_b:
            if end_a < start_b:
                return True
    return False

def make_link_precedes_fact(
    f1: str, t1: str, d1: str, q1: str,
    f2: str, t2: str, d2: str, q2: str,
) -> str:
    return f"linkPrecedes({f1}, {t1}, {d1}, {q1}, {f2}, {t2}, {d2}, {q2})."

def make_link_precedes_facts(
    f1: str, t1: str, d1: str, q1: str, ivs_a: List[Tuple[datetime, datetime]],
    f2: str, t2: str, d2: str, q2: str, ivs_b: List[Tuple[datetime, datetime]],
) -> List[str]:
    if check_link_precedes(ivs_a, ivs_b):
        return [make_link_precedes_fact(f1, t1, d1, q1, f2, t2, d2, q2)]
    return []

def collect_link_precedes_time_data(
    f1: str, t1: str, d1: str, q1: str,
    f2: str, t2: str, d2: str, q2: str,
    ivs_a: List[Tuple[datetime, datetime]],
    ivs_b: List[Tuple[datetime, datetime]],
) -> Optional[dict]:
    if not ivs_a or not ivs_b:
        return None
    chains = []
    for i, (_, end_a) in enumerate(ivs_a):
        for j, (start_b, _) in enumerate(ivs_b):
            if end_a < start_b:
                gap = (start_b - end_a).total_seconds()
                chains.append({
                    "link_a_pass": i + 1,
                    "link_b_pass": j + 1,
                    "link_a_end": iso_z(end_a),
                    "link_b_start": iso_z(start_b),
                    "gap_sec": gap,
                })
    if not chains:
        return None
    chains.sort(key=lambda c: c["gap_sec"])
    fact_str = make_link_precedes_fact(f1, t1, d1, q1, f2, t2, d2, q2)
    return {
        "link": fact_str.rstrip("."),
        "link_a": f"linkCapable({f1}, {t1}, {d1}, {q1})",
        "link_b": f"linkCapable({f2}, {t2}, {d2}, {q2})",
        "total_chains": len(chains),
        "shortest_gap_sec": chains[0]["gap_sec"],
        "chains": chains,
    }

def collect_time_data(frm: str, to: str, direction: str, quality: str,
                      ivs: List[Tuple[datetime, datetime]]) -> Optional[dict]:
    if not ivs:
        return None
    windows = []
    for start, end in ivs:
        dur = (end - start).total_seconds()
        windows.append({
            "start": iso_z(start),
            "end": iso_z(end),
            "duration_sec": dur,
        })
    return {
        "link": f"linkCapable({frm}, {to}, {direction}, {quality})",
        "from": frm,
        "to": to,
        "direction": direction,
        "quality": quality,
        "total_passes": len(ivs),
        "total_duration_sec": sum(w["duration_sec"] for w in windows),
        "windows": windows,
    }

def build_intervals(times: List[datetime],
                    step_s: int) -> List[Tuple[datetime, datetime]]:
    if not times:
        return []
    times = sorted(times)
    step  = timedelta(seconds=step_s)
    ivs, s, e = [], times[0], times[0]
    for t in times[1:]:
        if t - e == step:
            e = t
        else:
            ivs.append((s, e))
            s = e = t
    ivs.append((s, e))
    return ivs

def collect_intervals(
    series: Dict[datetime, Tuple[bool, bool]],
    step_s: int,
) -> Tuple[List[Tuple[datetime, datetime]], List[Tuple[datetime, datetime]]]:
    phys_times  = [dt for dt, (p, _) in series.items() if p]
    frame_times = [dt for dt, (_, f) in series.items() if f]
    return (build_intervals(phys_times, step_s),
            build_intervals(frame_times, step_s))

def lw(frm: str, to: str, direction: str, quality: str,
       ivs: List[Tuple[datetime, datetime]],
       window_registry: Optional[List[LinkWindowFact]] = None) -> List[str]:
    """Emit host-level linkCapable facts and retain concrete windows internally.

    MulVAL receives only the coarse linkCapable/4 fact.  Concrete contact
    windows are recorded in window_registry for time_analysis.json and for
    compiling compressed temporal facts such as temporalCrosslinkStep/3 and
    gsUplinkOverlapOpportunity/3. Keeping concrete windows out of input.P
    prevents the attack graph from duplicating the same logical path for every
    window combination.
    """
    if not ivs:
        return []

    out = [f"linkCapable({frm}, {to}, {direction}, {quality})."]

    if window_registry is not None:
        for start, end in ivs:
            wid = f"w_{len(window_registry) + 1:06d}"
            window_registry.append(LinkWindowFact(
                wid=wid, frm=frm, to=to,
                direction=direction, quality=quality,
                start=start, end=end,
            ))

    return out

def _sampled_windows_overlap(
    a: LinkWindowFact,
    b: LinkWindowFact,
    step_s: int,
) -> bool:
    """Return True when two sampled contact windows overlap.

    build_intervals() stores the last positive sample as the interval end.
    For overlap constraints, treat each positive sample as covering one
    sampling step so a one-sample contact window can still overlap another
    window observed at the same epoch.
    """
    step = timedelta(seconds=step_s)
    a_end = a.end + step
    b_end = b.end + step
    return max(a.start, b.start) < min(a_end, b_end)

def make_gs_uplink_overlap_opportunity_facts_and_data(
    windows: List[LinkWindowFact],
    step_s: int,
    ground_station_ids: set[str],
) -> Tuple[List[str], List[dict]]:
    """Compile uplink-window overlaps into gsUplinkOverlapOpportunity/3.

    The overlap calculation remains window-level, but MulVAL receives only a
    single summary fact per (SrcHost, GS, Sat).  This preserves the simultaneity
    constraint for command injection during a legitimate GS uplink opportunity
    without introducing concrete window-pair nodes into the attack graph.
    """
    if not windows or not ground_station_ids:
        return [], []

    uplinks = [
        w for w in windows
        if w.direction == "uplink" and w.quality == QUAL_FRAME
    ]
    gs_uplinks = [w for w in uplinks if w.frm in ground_station_ids]

    facts: set[str] = set()
    diagnostics: dict[tuple[str, str, str], dict] = {}

    for src in uplinks:
        for gs in gs_uplinks:
            if src.to != gs.to:
                continue
            if src.frm == gs.frm:
                continue
            if not _sampled_windows_overlap(src, gs, step_s):
                continue

            key = (src.frm, gs.frm, src.to)
            fact = f"gsUplinkOverlapOpportunity({src.frm}, {gs.frm}, {src.to})."
            facts.add(fact)

            overlap_start = max(src.start, gs.start)
            overlap_end = min(
                src.end + timedelta(seconds=step_s),
                gs.end + timedelta(seconds=step_s),
            )
            diagnostics.setdefault(key, {
                "source": src.frm,
                "ground_station": gs.frm,
                "satellite": src.to,
                "source_window": src.wid,
                "gs_window": gs.wid,
                "overlap_start": iso_z(overlap_start),
                "overlap_end": iso_z(overlap_end),
                "overlap_duration_sec": max(
                    0.0,
                    (overlap_end - overlap_start).total_seconds(),
                ),
                "self_legitimate_gs_window": False,
            })

    return sorted(facts), sorted(
        diagnostics.values(),
        key=lambda d: (d["satellite"], d["ground_station"], d["source"]),
    )

def make_temporal_crosslink_step_facts_and_data(
    windows: List[LinkWindowFact],
    satellite_ids: set[str],
    seed_satellite_sources: Optional[set[str]] = None,
    period_start: Optional[datetime] = None,
) -> Tuple[List[str], List[dict]]:
    """Emit one temporalCrosslinkStep/3 per ordered frame-level uplink->ISL hop."""
    if not windows or not satellite_ids:
        return [], []

    seed_satellite_sources = seed_satellite_sources or set()

    import heapq
    from collections import defaultdict

    initial_by_source: dict[str, list[LinkWindowFact]] = defaultdict(list)
    isl_by_from: dict[str, list[LinkWindowFact]] = defaultdict(list)

    for w in windows:
        if w.direction == "uplink" and w.quality == QUAL_FRAME and w.to in satellite_ids:
            initial_by_source[w.frm].append(w)
        elif (
            w.direction == "isl"
            and w.quality == QUAL_FRAME
            and w.frm in satellite_ids and w.to in satellite_ids
            and w.frm != w.to
        ):
            isl_by_from[w.frm].append(w)

    for lst in initial_by_source.values():
        lst.sort(key=lambda w: (w.end, w.start, w.to))
    for lst in isl_by_from.values():
        lst.sort(key=lambda w: (w.start, w.end, w.to))

    facts: set[str] = set()
    diagnostics: dict[tuple[str, str, str], dict] = {}

    sources = set(initial_by_source.keys()) | {s for s in seed_satellite_sources if s in satellite_ids}

    for src in sorted(sources):
        initial_windows = initial_by_source.get(src, [])
        earliest: dict[str, datetime] = {}
        heap: list[tuple[datetime, str]] = []

        if src in seed_satellite_sources and period_start is not None:
            earliest[src] = period_start
            heapq.heappush(heap, (period_start, src))

        for w in initial_windows:
            arrival = w.end
            if w.to not in earliest or arrival < earliest[w.to]:
                earliest[w.to] = arrival
                heapq.heappush(heap, (arrival, w.to))

        while heap:
            cur_time, relay = heapq.heappop(heap)
            if earliest.get(relay) != cur_time:
                continue

            for isl in isl_by_from.get(relay, []):
                # Keep the same strict ordering semantics used by linkPrecedes/8.
                if isl.start <= cur_time:
                    continue

                target = isl.to
                key = (src, relay, target)
                facts.add(f"temporalCrosslinkStep({src}, {relay}, {target}).")
                diagnostics.setdefault(key, {
                    "source": src,
                    "relay_satellite": relay,
                    "target_satellite": target,
                    "source_reach_time": iso_z(cur_time),
                    "isl_window": isl.wid,
                    "isl_start": iso_z(isl.start),
                    "isl_end": iso_z(isl.end),
                })

                new_arrival = isl.end
                if target not in earliest or new_arrival < earliest[target]:
                    earliest[target] = new_arrival
                    heapq.heappush(heap, (new_arrival, target))

    return sorted(facts), sorted(
        diagnostics.values(),
        key=lambda d: (d["source"], d["relay_satellite"], d["target_satellite"]),
    )

def collect_window_registry_time_data(
    windows: List[LinkWindowFact],
) -> List[dict]:
    """Return time_analysis.json diagnostics for concrete window IDs."""
    return [
        {
            "window_id": w.wid,
            "from": w.frm,
            "to": w.to,
            "direction": w.direction,
            "quality": w.quality,
            "start": iso_z(w.start),
            "end": iso_z(w.end),
            "duration_sec": (w.end - w.start).total_seconds(),
        }
        for w in windows
    ]

__all__ = [name for name in globals() if not name.startswith("__")]
