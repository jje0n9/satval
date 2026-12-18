import csv
import os as _os
import re
from typing import Dict, List, Optional, Set, Tuple

# Constants (loaded from CSV data files)
# ─────────────────────────────────────────────

import os as _os

_PACKAGE_DIR = _os.path.dirname(_os.path.abspath(__file__))
_PROJECT_DIR = _os.path.dirname(_PACKAGE_DIR)
_DATA_DIR = _os.path.join(_PACKAGE_DIR, "data")
# CSV data files: prefer package-local data, then legacy ../data, then project root.
if not _os.path.isdir(_DATA_DIR):
    _DATA_DIR = _os.path.join(_PROJECT_DIR, "data")
if not _os.path.isdir(_DATA_DIR):
    _DATA_DIR = _PROJECT_DIR


def _load_nrs_l_to_prob(path: str) -> Dict[int, float]:
    """Load NRS likelihood-to-probability mapping from CSV."""
    mapping: Dict[int, float] = {}
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            mapping[int(row["nrs_l"])] = float(row["probability"])
    return mapping


def _load_fact_to_sparta(
    path: str,
) -> Dict[str, Tuple[str, Optional[Tuple[str, str]], Optional[Tuple[int, int]]]]:
    """Load fact_name → (sparta_id, (dir, qual), (src_idx, tgt_idx)) from CSV."""
    mapping: Dict[str, Tuple[str, Optional[Tuple[str, str]], Optional[Tuple[int, int]]]] = {}
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            sparta_id = row["sparta_id"].strip()
            req_dir = (row.get("req_dir") or "").strip()
            req_qual = (row.get("req_qual") or "").strip()
            src_idx_s = (row.get("src_arg_idx") or "").strip()
            tgt_idx_s = (row.get("tgt_arg_idx") or "").strip()

            dir_qual: Optional[Tuple[str, str]] = None
            if req_dir and req_qual:
                dir_qual = (req_dir, req_qual)

            idx_pair: Optional[Tuple[int, int]] = None
            if src_idx_s and tgt_idx_s:
                idx_pair = (int(src_idx_s), int(tgt_idx_s))

            mapping[row["fact_name"].strip()] = (sparta_id, dir_qual, idx_pair)
    return mapping


def _load_static_facts(path: str) -> Set[str]:
    """Load static fact names from CSV."""
    facts: Set[str] = set()
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            facts.add(row["fact_name"].strip())
    return facts


def _load_cvss_prob(path: str) -> Dict[str, float]:
    """Load CVE → probability mapping from CSV."""
    mapping: Dict[str, float] = {}
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            mapping[row["cve_id"].strip()] = float(row["probability"])
    return mapping


def _load_show_prefixes(path: str) -> Tuple[str, ...]:
    # LEGACY/UNUSED: retained for compatibility with older risk scripts.
    """Load predicate names from CSV and append '(' for startswith matching."""
    prefixes: List[str] = []
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            name = row["prefix"].strip()
            if name:
                prefixes.append(name + "(")
    return tuple(prefixes)


NRS_L_TO_PROB: Dict[int, float] = _load_nrs_l_to_prob(
    _os.path.join(_DATA_DIR, "nrs_l_to_prob.csv")
)
FACT_TO_SPARTA: Dict[str, Tuple[str, Optional[Tuple[str, str]], Optional[Tuple[int, int]]]] = (
    _load_fact_to_sparta(_os.path.join(_DATA_DIR, "fact_to_sparta.csv"))
)
STATIC_FACTS: Set[str] = _load_static_facts(
    _os.path.join(_DATA_DIR, "static_facts.csv")
)
_cvss_path = _os.path.join(_DATA_DIR, "cvss_prob.csv")
CVSS_PROB: Dict[str, float] = _load_cvss_prob(_cvss_path) if _os.path.exists(_cvss_path) else {}
# LEGACY/UNUSED: no current code path reads SHOW_PREFIXES.
SHOW_PREFIXES: Tuple[str, ...] = _load_show_prefixes(
    _os.path.join(_DATA_DIR, "show_prefixes.csv")
)

# LEGACY/UNUSED: the CLI now auto-detects attackGoal nodes unless --goal-regex is
# provided. Kept so older imports do not break.
DEFAULT_GOAL_REGEX = r"^denial[(]satellite_mission[)]$"
DEFAULT_FALLBACK_HORIZON_SECONDS = 86400.0
HELPER_FEASIBILITY_FACTS: Set[str] = {
    "relayContact",
    "relayReachable",
}
NON_SCORING_PREDICATES: Set[str] = {
    "canUseRFReceiver",
    "canUseRFTransmitter",
    "compLinkCapable",
    "execCode",
    "netAccess",
}
REPORTABLE_RECON_SPARTA_PREFIXES: Tuple[str, ...] = (
    "REC-0005",
    "REC-0005.",
)
_RE_SPARTA_ID_FROM_RULE = re.compile(r"\(\s*([A-Z]{2,4})(?:-|\s+)(\d{4})(?:[.\s]+(\d{2}))?(?=\s|\))")

# ─────────────────────────────────────────────
