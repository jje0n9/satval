# SatVAL input generator utilities.
from __future__ import annotations

from datetime import datetime, timezone, timedelta
from typing import Any, Optional, List

import yaml
from skyfield.api import EarthSatellite

from .constants import *

def parse_utc(ts: Optional[str]) -> Optional[datetime]:
    if ts is None:
        return None
    ts = ts.strip()
    if ts.endswith("Z"):
        ts = ts[:-1] + "+00:00"
    return datetime.fromisoformat(ts).astimezone(timezone.utc)

def iter_times(start: datetime, end: datetime, step_s: int) -> List[datetime]:
    out, t, step = [], start, timedelta(seconds=step_s)
    while t <= end:
        out.append(t)
        t += step
    return out

def elevation_deg(obs, sat: EarthSatellite, t) -> float:
    alt, _, _ = (sat - obs).at(t).altaz()
    return float(alt.degrees)

def slant_range_km(obs, sat: EarthSatellite, t) -> float:
    return float((sat - obs).at(t).distance().km)

def safe_atom(x: str, field: str) -> str:
    x = str(x).strip()
    if not ATOM_RE.match(x):
        raise ValueError(f"{field} must be safe atom. Got: {x!r}")
    return x

def safe_atom_opt(x: Any, field: str) -> Optional[str]:
    if x is None:
        return None
    x = str(x).strip()
    if x == "" or x.lower() == "null":
        return None
    if not ATOM_RE.match(x):
        raise ValueError(f"{field} must be safe atom. Got: {x!r}")
    return x

def float_opt(x: Any, field: str) -> Optional[float]:
    if x is None:
        return None
    if isinstance(x, str) and x.strip().lower() in ("", "null"):
        return None
    try:
        return float(x)
    except (TypeError, ValueError):
        raise ValueError(f"{field} must be float. Got: {x!r}")

def atoms_opt(x: Any, field: str) -> Optional[List[str]]:
    if x is None:
        return None
    if isinstance(x, str):
        a = safe_atom_opt(x, field)
        return [a] if a else None
    if isinstance(x, list):
        out = [safe_atom_opt(v, f"{field}[{i}]") for i, v in enumerate(x)]
        out = [a for a in out if a]
        return out or None
    a = safe_atom_opt(str(x), field)
    return [a] if a else None

def _bool_opt(x: Any, default: bool) -> bool:
    if x is None:
        return default
    if isinstance(x, bool):
        return x
    if isinstance(x, str):
        v = x.strip().lower()
        if v in ("true", "yes", "y", "1", "on"):
            return True
        if v in ("false", "no", "n", "0", "off"):
            return False
    return bool(x)

def _asset_scope_opt(x: Any, field: str) -> Optional[str]:
    scope = safe_atom_opt(x, field)
    if scope is None:
        return None
    if scope not in (ASSET_SCOPE_DETAILED, ASSET_SCOPE_BOUNDARY_ONLY):
        raise ValueError(
            f"{field} must be {ASSET_SCOPE_DETAILED!r} or "
            f"{ASSET_SCOPE_BOUNDARY_ONLY!r}. Got: {scope!r}"
        )
    return scope

def _in_list(x: Optional[str], xs: Optional[List[str]]) -> bool:
    return True if xs is None else (x is not None and x in xs)

def _lists_overlap(a: Optional[List[str]], b: Optional[List[str]]) -> bool:
    if a is None or b is None:
        return True
    return bool(set(a) & set(b))

def iso_z(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")

def load_yaml(path: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"Not found: {path}")
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}

def load_yaml_documents(path: Path) -> List[Any]:
    if not path.exists():
        raise FileNotFoundError(f"Not found: {path}")
    docs = [doc for doc in yaml.safe_load_all(path.read_text(encoding="utf-8")) if doc is not None]
    return docs or [{}]

def nested(d: dict, path: str, default=None):
    cur = d
    for k in path.split("."):
        if not isinstance(cur, dict) or k not in cur:
            return default
        cur = cur[k]
    return cur

def int_opt(x: Any, field: str) -> Optional[int]:
    if x is None:
        return None
    if isinstance(x, str) and x.strip().lower() in ("", "null"):
        return None
    try:
        return int(x)
    except (TypeError, ValueError):
        raise ValueError(f"{field} must be integer. Got: {x!r}")

def all_present(*vals) -> bool:
    return all(v is not None for v in vals)

__all__ = [name for name in globals() if not name.startswith("__")]
