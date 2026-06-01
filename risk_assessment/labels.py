import re
from typing import Dict, List, Optional, Set, Tuple

from .config import (
    CVSS_PROB, FACT_TO_SPARTA, HELPER_FEASIBILITY_FACTS,
    NON_SCORING_PREDICATES, NRS_L_TO_PROB, REPORTABLE_RECON_SPARTA_PREFIXES,
    STATIC_FACTS, _RE_SPARTA_ID_FROM_RULE,
)
from .models import Node, TimeAnalysis

def nrs_likelihood(sparta_id: str, env: str,
                   nrs: Dict[str, Dict[str, int]]) -> float:
    if sparta_id not in nrs:
        return 1.0
    l_val = nrs[sparta_id].get(f"{env}_L", 3)
    return float(NRS_L_TO_PROB.get(l_val, 0.5))


def nrs_impact(sparta_id: str, env: str,
               nrs: Dict[str, Dict[str, int]]) -> Optional[int]:
    if sparta_id not in nrs:
        return None
    return nrs[sparta_id].get(f"{env}_I")


# ─────────────────────────────────────────────
# Fact/SPARTA helpers
# Fix [1]: label-based detection, not ntype-based
# Fix [new-2]: FACT_TO_SPARTA arg-position based endpoint extraction
# ─────────────────────────────────────────────

def get_fact_name(label: str) -> Optional[str]:
    pred = label.split("(", 1)[0].strip()
    if pred in HELPER_FEASIBILITY_FACTS:
        return None
    for fact in FACT_TO_SPARTA:
        if label == fact or label.startswith(fact + "("):
            return fact
    return None


def get_sparta_id(label: str) -> Optional[str]:
    fact = get_fact_name(label)
    if not fact:
        return None
    return FACT_TO_SPARTA[fact][0]


def _sparta_id_from_rule_label(label: str) -> Optional[str]:
    if re.search(r"\(\s*Helper\b", label):
        return None
    m = _RE_SPARTA_ID_FROM_RULE.search(label)
    if not m:
        return None
    tactic = m.group(1)
    num = m.group(2)
    sub = m.group(3)
    return f"{tactic}-{num}.{sub}" if sub else f"{tactic}-{num}"


def get_context_sparta_id(
    nid: int,
    nodes: Dict[int, Node],
    children: Dict[int, List[int]],
    path_members: Optional[Set[int]] = None,
) -> Optional[str]:
    """Resolve a SPARTA ID from direct mapping or the selected deriving RULE.

    MulVAL edges point from a derived node to the rule(s) that can derive it.
    Parent rules consume the node as a precondition, so using parents here would
    incorrectly score helper/precondition nodes with their consumer technique.
    """
    if is_non_scoring_predicate(nodes[nid].label):
        return None

    direct = get_sparta_id(nodes[nid].label)
    if direct:
        return direct

    rule_ids = children.get(nid, [])
    if path_members is not None:
        selected = [rid for rid in rule_ids if rid in path_members]
        if selected:
            rule_ids = selected

    for rid in rule_ids:
        rule_label = nodes[rid].label
        if not rule_label.startswith("RULE "):
            continue
        sid = _sparta_id_from_rule_label(rule_label)
        if sid:
            return sid
    return None


def get_required_link_condition(label: str) -> Optional[Tuple[str, str]]:
    fact = get_fact_name(label)
    if not fact:
        return None
    return FACT_TO_SPARTA[fact][1]


def is_attack_node(label: str) -> bool:
    """Fix [1]: attack node detection by label, regardless of ntype."""
    return get_fact_name(label) is not None


def is_static_fact(label: str) -> bool:
    return any(label.startswith(k + "(") or label == k for k in STATIC_FACTS)


def _predicate_name(label: str) -> str:
    return label.split("(", 1)[0].strip()


def is_non_scoring_predicate(label: str) -> bool:
    return _predicate_name(label) in NON_SCORING_PREDICATES


def is_reportable_sparta_id(sparta_id: Optional[str]) -> bool:
    """Return whether a SPARTA ID should drive risk/report scenario grouping.

    REC is not excluded wholesale: REC-0005 eavesdropping/intercept/scanning
    techniques remain reportable, while generic derived reconnaissance facts
    such as REC-0003 knowledge conditions stay as supporting evidence.
    """
    if not sparta_id:
        return False
    if sparta_id.startswith("REC-"):
        return any(
            sparta_id == prefix.rstrip(".") or sparta_id.startswith(prefix)
            for prefix in REPORTABLE_RECON_SPARTA_PREFIXES
        )
    return True


def cvss_probability_for_label(label: str) -> Optional[Tuple[str, float]]:
    if not label.startswith("vulExists("):
        return None
    for cve, prob in CVSS_PROB.items():
        if cve in label:
            return cve, prob
    return None


def parse_label_args(label: str) -> List[str]:
    """
    Extract positional arguments from a predicate label.
    Fix [new-2]: handles names with hyphens/dots (gs_net, sat-1, sat1.core).
    Only splits on top-level commas (no nested parens assumed in atom args).
    """
    m = re.match(r"^\w[^(]*\((.+)\)$", label)
    if not m:
        return []
    return [a.strip() for a in m.group(1).split(",")]


def get_link_endpoints(label: str, fact_name: str) -> Tuple[Optional[str], Optional[str]]:
    """
    Fix [new-2]: Use FACT_TO_SPARTA arg-position index (src_idx, tgt_idx).
    Avoids wrong src/tgt when predicate has 3+ args.
    Returns (None, None) if no index defined or args too short.
    """
    entry = FACT_TO_SPARTA.get(fact_name)
    if not entry or entry[2] is None:
        return None, None
    src_idx, tgt_idx = entry[2]
    args = parse_label_args(label)
    src = args[src_idx] if src_idx < len(args) else None
    tgt = args[tgt_idx] if tgt_idx < len(args) else None
    return src, tgt


# ─────────────────────────────────────────────
# Visibility factor
# Visibility factor from time_analysis.json
# Fix [3]: flexible time parsing
# ─────────────────────────────────────────────

def compute_visibility_factor(
    attack_label: str,
    time_analysis: TimeAnalysis,
) -> float:
    """
    visibility_i = union(matching link windows) / analysis_horizon

    Match LinkTimeInfo entries by (from, to, dir, qual) and return the
    fraction of the analysis horizon where the required link is available.
    Return 1.0 for techniques that do not require an RF link.
    """
    horizon = time_analysis.horizon_seconds
    if horizon <= 0:
        return 0.0
    if time_analysis.assume_all_visible:
        return 1.0

    req = get_required_link_condition(attack_label)
    if req is None:
        return 1.0  # no RF link required

    req_dir, req_qual = req
    fact_name = get_fact_name(attack_label)
    src, tgt = get_link_endpoints(attack_label, fact_name or "")

    # Match links in increasingly permissive passes.
    total_duration = 0.0
    matched = False

    # Pass 1: exact (src, tgt, dir, qual) match.
    for lk in time_analysis.links:
        if lk.dir_ != req_dir or lk.qual != req_qual:
            continue
        if src and lk.from_ != src:
            continue
        if tgt and lk.to != tgt:
            continue
        total_duration += lk.total_duration_sec
        matched = True

    # Pass 2: match tgt + dir/qual, ignoring src.
    if not matched and tgt:
        for lk in time_analysis.links:
            if lk.dir_ != req_dir or lk.qual != req_qual:
                continue
            if lk.to != tgt:
                continue
            total_duration += lk.total_duration_sec
            matched = True

    # Pass 3: match dir/qual only.
    if not matched:
        for lk in time_analysis.links:
            if lk.dir_ != req_dir or lk.qual != req_qual:
                continue
            total_duration += lk.total_duration_sec

    if total_duration <= 0:
        return 0.0

    return min(1.0, total_duration / horizon)


def collect_linkwindow_labels(nodes: Dict[int, Node]) -> List[str]:
    # LEGACY/UNUSED: old linkWindow mode called this; linkCapable mode does not.
    """Kept for backward compatibility — returns empty in linkCapable mode."""
    return []


# ─────────────────────────────────────────────
# Attack node probability
#   p_i = NRS_L_i × V_i
# ─────────────────────────────────────────────

def compute_attack_node_prob(
    label: str,
    nrs: Dict[str, Dict[str, int]],
    env: str,
    time_analysis: TimeAnalysis,
) -> float:
    # LEGACY/UNUSED: compute_path_probability now performs node scoring inline.
    sid = get_sparta_id(label)
    if sid is None:
        return 1.0
    L_i = nrs_likelihood(sid, env, nrs)
    V_i = compute_visibility_factor(label, time_analysis)
    return L_i * V_i


# ─────────────────────────────────────────────
# Path enumeration
# Risk-report enumerates unordered AND/OR proof scenarios.
# ─────────────────────────────────────────────

