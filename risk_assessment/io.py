import csv
import json as _json
import math
import os as _os
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional, Tuple

from .models import LinkTimeInfo, Node, TimeAnalysis, TimeWindow

def parse_iso_utc(s: str) -> Optional[datetime]:
    s = str(s).strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(s).astimezone(timezone.utc)
    except Exception:
        return None


# ─────────────────────────────────────────────
# time_analysis.json loading
# ─────────────────────────────────────────────

def load_time_analysis(path: str) -> TimeAnalysis:
    """Load time_analysis.json into a TimeAnalysis object."""
    with open(path, "r", encoding="utf-8") as f:
        obj = _json.load(f)

    period = obj.get("period", {})
    p_start = parse_iso_utc(period.get("start", ""))
    p_end = parse_iso_utc(period.get("end", ""))
    if not p_start or not p_end:
        raise ValueError(f"Cannot parse period from {path}")

    horizon = (p_end - p_start).total_seconds()
    step = obj.get("step_s")
    if step is not None and (isinstance(step, bool) or not isinstance(step, (int, float))
                             or not math.isfinite(step) or step <= 0):
        raise ValueError(f"Invalid sampling interval in {path}")

    links: List[LinkTimeInfo] = []
    for lk in obj.get("links", []):
        windows: List[TimeWindow] = []
        for w in lk.get("windows", []):
            ws = parse_iso_utc(w["start"])
            we = parse_iso_utc(w["end"])
            if ws and we:
                windows.append(TimeWindow(start=ws, end=we))
        links.append(LinkTimeInfo(
            from_=lk.get("from", ""),
            to=lk.get("to", ""),
            dir_=lk.get("direction", ""),
            qual=lk.get("quality", ""),
            windows=windows,
            total_duration_sec=lk.get("total_duration_sec", 0.0),
        ))

    return TimeAnalysis(
        horizon_seconds=horizon,
        step_seconds=step or 0.0,
        period_start=p_start,
        period_end=p_end,
        links=links,
        multi_pass=obj.get("multi_pass", []),
        temporal_crosslink_steps=obj.get("temporal_crosslink_steps", []),
        gs_uplink_overlap_opportunities=obj.get("gs_uplink_overlap_opportunities", []),
    )


def make_assumed_time_analysis(horizon_seconds: float) -> TimeAnalysis:
    """Build a neutral time model for legacy MulVAL runs without time_analysis.json.

    In this mode, temporal/RF visibility is treated as already reflected in the
    graph input. NRS likelihood still applies, but missing time windows do not
    zero out otherwise valid attack paths.
    """
    horizon = max(1.0, float(horizon_seconds))
    start = datetime(1970, 1, 1, tzinfo=timezone.utc)
    return TimeAnalysis(
        horizon_seconds=horizon,
        period_start=start,
        period_end=start + timedelta(seconds=horizon),
        links=[],
        multi_pass=[],
        temporal_crosslink_steps=[],
        gs_uplink_overlap_opportunities=[],
        assume_all_visible=True,
    )


# ─────────────────────────────────────────────
# Attack label argument parsing
# Fix [2]: extract (from, to) from attack node label
# e.g. uplinkJammed(att, sat1) -> from=att, to=sat1
# ─────────────────────────────────────────────

# OBSOLETE DUPLICATE DEFINITIONS:
# The initial implementations below were superseded by the arg-index-aware
# versions in the Fact/SPARTA helpers section. They are commented out instead of
# deleted so the migration history remains visible.
#
# def parse_label_args(label: str) -> List[str]:
#     """Extract positional arguments from a predicate label."""
#     m = re.match(r"^\w+\((.+)\)$", label)
#     if not m:
#         return []
#     return [a.strip() for a in m.group(1).split(",")]
#
#
# def get_link_endpoints(label: str, fact_name: str) -> Tuple[Optional[str], Optional[str]]:
#     """
#     Fix [2]: Extract (from, to) from attack label based on fact semantics.
#     Convention: first arg = attacker/source, second arg = target.
#     Returns (from_, to) or (None, None) if cannot parse.
#     """
#     args = parse_label_args(label)
#     if len(args) >= 2:
#         return args[0], args[1]
#     return None, None


# ─────────────────────────────────────────────
# File loading
# ─────────────────────────────────────────────

def load_vertices(path: str) -> Dict[int, Node]:
    nodes: Dict[int, Node] = {}
    with open(path, newline="") as f:
        for row in csv.reader(f):
            if len(row) < 4:
                continue
            try:
                vid = int(row[0])
                nodes[vid] = Node(label=row[1], ntype=row[2], is_fact=int(row[3]))
            except (ValueError, IndexError):
                continue
    return nodes


def load_arcs(path: str) -> Tuple[Dict[int, List[int]], Dict[int, List[int]]]:
    children: Dict[int, List[int]] = {}
    parents:  Dict[int, List[int]] = {}
    with open(path, newline="") as f:
        for row in csv.reader(f):
            if len(row) < 2:
                continue
            try:
                p, c = int(row[0]), int(row[1])
                children.setdefault(p, []).append(c)
                parents.setdefault(c, []).append(p)
            except (ValueError, IndexError):
                continue
    return children, parents


def load_nrs(path: str) -> Dict[str, Dict[str, int]]:
    nrs: Dict[str, Dict[str, int]] = {}
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            sid = row.get("sparta_id", "").strip()
            if not sid:
                continue
            nrs[sid] = {
                "high_L": int(row.get("high_L", 3)),
                "med_L":  int(row.get("med_L",  3)),
                "low_L":  int(row.get("low_L",  3)),
                "high_I": int(row.get("high_I", 3)),
                "med_I":  int(row.get("med_I",  3)),
                "low_I":  int(row.get("low_I",  3)),
            }
    return nrs


def load_json_optional(path: Optional[str]) -> Optional[dict]:
    if not path:
        return None
    if not _os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as f:
        obj = _json.load(f)
    return obj if isinstance(obj, dict) else {"value": obj}


def resolve_time_analysis_path(explicit_path: Optional[str],
                               vertices_path: str) -> Optional[str]:
    """Return explicit or auto-discovered time_analysis.json path."""
    if explicit_path:
        return explicit_path

    vertices_dir = _os.path.dirname(_os.path.abspath(vertices_path)) or _os.getcwd()
    search_dirs = [vertices_dir]
    cwd = _os.getcwd()
    if _os.path.abspath(cwd) != _os.path.abspath(vertices_dir):
        search_dirs.append(cwd)

    for directory in search_dirs:
        candidates = [
            _os.path.join(directory, "input_time_analysis.json"),
            _os.path.join(directory, "time_analysis.json"),
        ]
        try:
            candidates.extend(
                _os.path.join(directory, name)
                for name in sorted(_os.listdir(directory))
                if name.endswith("_time_analysis.json")
            )
        except OSError:
            pass
        for candidate in candidates:
            if _os.path.exists(candidate):
                return candidate
    return None


