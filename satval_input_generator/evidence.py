# SatVAL evidence extraction.
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Optional, List, Dict, Tuple

from .constants import *
from .models import *
from .utils import *
from .rules import *
from .scenario import *

_RE_COMPONENT_OF = re.compile(
    r"componentOf\(\s*([A-Za-z0-9_]+)\s*,\s*([A-Za-z0-9_]+)\s*\)"
)
_RE_NET_SVC_RF = re.compile(
    r"networkServiceInfo\(\s*([A-Za-z0-9_]+)\s*,"   # host (component)
    r"\s*[^,]+,"                                      # service
    r"\s*rf\s*,"                                      # protocol = rf
)
_RE_LINK_CAPABLE_FACT = re.compile(
    r"^linkCapable\(\s*([A-Za-z0-9_]+)\s*,\s*([A-Za-z0-9_]+)\s*,"
    r"\s*([A-Za-z0-9_]+)\s*,\s*([A-Za-z0-9_]+)\s*\)\.$"
)
_RE_LINK_PRECEDES_FACT = re.compile(
    r"^linkPrecedes\(\s*([A-Za-z0-9_]+)\s*,\s*([A-Za-z0-9_]+)\s*,"
    r"\s*([A-Za-z0-9_]+)\s*,\s*([A-Za-z0-9_]+)\s*,\s*([A-Za-z0-9_]+)\s*,"
    r"\s*([A-Za-z0-9_]+)\s*,\s*([A-Za-z0-9_]+)\s*,\s*([A-Za-z0-9_]+)\s*\)\.$"
)
_RE_TEMPORAL_CROSSLINK_STEP_FACT = re.compile(
    r"^temporalCrosslinkStep\(\s*([A-Za-z0-9_]+)\s*,\s*([A-Za-z0-9_]+)\s*,\s*([A-Za-z0-9_]+)\s*\)\.$"
)
_RE_GS_UPLINK_OVERLAP_OPPORTUNITY_FACT = re.compile(
    r"^gsUplinkOverlapOpportunity\(\s*([A-Za-z0-9_]+)\s*,\s*([A-Za-z0-9_]+)\s*,\s*([A-Za-z0-9_]+)\s*\)\.$"
)
_RE_FACT_TERM = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*\((.*)\)\s*\.\s*$", re.DOTALL)

INTERNAL_FACT_PREDICATES = {
    "componentOf",
    "subComponentOf",
    "dependsOn",
    "installedOn",
    "runsOn",
    "networkServiceInfo",
}
SECURITY_FACT_PREDICATES = {
    "vulExists",
    "vulProperty",
    "hasAccount",
    "hasCredential",
    "principalCompromised",
    "accessFile",
    "canAccessFile",
    "execCode",
}
CONTROL_FACT_PREDICATES = {
    "control",
    "controls",
    "controlPath",
    "commandPath",
    "hasControl",
    "canCommand",
    "cmdAccess",
}
DETAILED_STATIC_FACT_PREDICATES = (
    INTERNAL_FACT_PREDICATES
    | SECURITY_FACT_PREDICATES
    | CONTROL_FACT_PREDICATES
)

SATELLITE_RF_ATTRS = (
    "ul_rx_freq",
    "ul_rx_gain",
    "ul_rx_bw",
    "ul_rx_nf",
    "ul_rx_snr",
    "ul_rx_cn0",
    "ul_rx_mods",
    "ul_rx_wfs",
    "dl_tx_freq",
    "dl_tx_pw",
    "dl_tx_gain",
    "dl_tx_bw",
    "dl_tx_mods",
    "dl_tx_wfs",
    "ul_tx_freq",
    "ul_tx_pw",
    "ul_tx_gain",
    "ul_tx_bw",
    "ul_tx_mod",
    "ul_tx_wf",
)

SATELLITE_DETAILED_LINK_SECURITY_ATTRS = (
    ("trust_domain", "trust_domain"),
    ("isl_frame_class", "isl.frame_class"),
    ("isl_protocol", "isl.protocol"),
    ("isl_auth_domain", "isl.auth_domain"),
    ("crosslink_role", "isl.role"),
)

BOUNDARY_ONLY_IGNORED_ATTRS = SATELLITE_DETAILED_LINK_SECURITY_ATTRS

def extract_rf_components(static_text: str) -> Dict[str, List[str]]:

    sat_comps: Dict[str, List[str]] = {}
    for m in _RE_COMPONENT_OF.finditer(static_text):
        comp, sat_id = m.group(1), m.group(2)
        sat_comps.setdefault(sat_id, []).append(comp)

    rf_hosts: set = set()
    for m in _RE_NET_SVC_RF.finditer(static_text):
        rf_hosts.add(m.group(1))

    result: Dict[str, List[str]] = {}
    for sat_id, comps in sat_comps.items():
        rf_comps = [c for c in comps if c in rf_hosts]
        if rf_comps:
            result[sat_id] = rf_comps

    return result

def iter_static_facts(static_text: str) -> List[Tuple[str, List[str], str]]:
    facts: List[Tuple[str, List[str], str]] = []
    for raw_line in static_text.splitlines():
        line = raw_line.split("%", 1)[0].strip()
        if not line:
            continue
        m = _RE_FACT_TERM.match(line)
        if not m:
            continue
        pred = m.group(1)
        args = split_top_level_args(m.group(2))
        facts.append((pred, args, line))
    return facts

def collect_static_detail_evidence(static_text: str,
                                   satellite_ids: set[str]) -> Dict[str, List[str]]:
    component_owner: Dict[str, str] = {}
    for pred, args, _line in iter_static_facts(static_text):
        if pred == "componentOf" and len(args) >= 2 and args[1] in satellite_ids:
            component_owner[args[0]] = args[1]

    evidence: Dict[str, List[str]] = {sat_id: [] for sat_id in satellite_ids}
    for pred, args, line in iter_static_facts(static_text):
        if pred not in DETAILED_STATIC_FACT_PREDICATES:
            continue
        touched: set[str] = set()
        for arg in args:
            if arg in satellite_ids:
                touched.add(arg)
            if arg in component_owner:
                touched.add(component_owner[arg])
        for sat_id in touched:
            evidence.setdefault(sat_id, []).append(line)
    return {sat_id: lines for sat_id, lines in evidence.items() if lines}

def extract_target_satellites_from_goals(static_text: str,
                                         satellite_ids: set[str]) -> List[str]:
    targets: set[str] = set()
    for m in ATTACK_GOAL_RE.finditer(static_text):
        for atom in re.findall(r"\b[A-Za-z0-9_]+\b", m.group(1)):
            if atom in satellite_ids:
                targets.add(atom)
    return sorted(targets)

def collect_satellite_yaml_detail_evidence(sat: SatCfg) -> List[str]:
    """Return YAML fields that imply the satellite is modeled beyond TLE geometry."""
    evidence: List[str] = []
    if any(getattr(sat, attr) is not None for attr in SATELLITE_RF_ATTRS):
        evidence.append("rf")
    for attr, label in SATELLITE_DETAILED_LINK_SECURITY_ATTRS:
        if getattr(sat, attr) is not None:
            evidence.append(label)
    return evidence

def classify_asset_scopes(sc: Scenario,
                          static_text: str) -> Tuple[Dict[str, AssetScopeRecord], List[str]]:
    satellite_ids = {sat.id for sat in sc.sats}
    goal_targets = set(extract_target_satellites_from_goals(static_text, satellite_ids))
    target_ids = goal_targets
    static_evidence = collect_static_detail_evidence(static_text, satellite_ids)

    records: Dict[str, AssetScopeRecord] = {}
    warnings: List[str] = []

    records[sc.att_id] = AssetScopeRecord(
        asset_id=sc.att_id,
        asset_type="attacker",
        role="attacker",
        asset_scope=ASSET_SCOPE_DETAILED,
        scope_source="classifier",
        reasons=["attacker_asset"],
    )
    if sc.gs_id:
        records[sc.gs_id] = AssetScopeRecord(
            asset_id=sc.gs_id,
            asset_type="ground_station",
            role="ground_station",
            asset_scope=ASSET_SCOPE_DETAILED,
            scope_source="classifier",
            reasons=["known_owned_ground_station"],
        )

    unknown_targets = sorted(target_ids - satellite_ids)
    for sat_id in unknown_targets:
        msg = f"target satellite {sat_id!r} is not present in scenario satellites"
        warnings.append(msg)

    for sat in sc.sats:
        reasons: List[str] = []
        record_warnings: List[str] = []
        static_detail = static_evidence.get(sat.id, [])
        yaml_detail = collect_satellite_yaml_detail_evidence(sat)
        detail_evidence = static_detail + [f"satellite_yaml.{field}" for field in yaml_detail]

        if sat.id in target_ids:
            reasons.append("target_satellite")
        if sat.is_rogue:
            reasons.append("rogue_or_attacker_satellite")
        if static_detail:
            reasons.append("static_internal_security_or_control_model")
        if yaml_detail:
            reasons.append("yaml_link_or_security_model")

        explicit_scope = sat.asset_scope
        if explicit_scope == ASSET_SCOPE_DETAILED:
            reasons.append("explicit_modeling_asset_scope")
            scope = ASSET_SCOPE_DETAILED
            source = "satellite_modeling"
        elif reasons:
            scope = ASSET_SCOPE_DETAILED
            source = "classifier"
            if explicit_scope == ASSET_SCOPE_BOUNDARY_ONLY:
                msg = (
                    f"{sat.id} requested boundary_only but has target/attacker or "
                    "detailed link/security/control model evidence; using detailed"
                )
                record_warnings.append(msg)
                warnings.append(msg)
        elif explicit_scope == ASSET_SCOPE_BOUNDARY_ONLY:
            scope = ASSET_SCOPE_BOUNDARY_ONLY
            source = "satellite_modeling"
            reasons.append("explicit_modeling_asset_scope")
        else:
            scope = ASSET_SCOPE_BOUNDARY_ONLY
            source = "classifier"
            reasons.append("no_detailed_link_security_or_control_model")

        if sat.modeling_role:
            role = sat.modeling_role
        elif sat.is_rogue:
            role = "attacker"
        elif sat.id in target_ids:
            role = "target_space"
        elif scope == ASSET_SCOPE_BOUNDARY_ONLY:
            role = "boundary_orbital_asset"
        else:
            role = "satellite"

        if scope == ASSET_SCOPE_BOUNDARY_ONLY and detail_evidence:
            msg = f"{sat.id} remains boundary_only despite detailed model evidence"
            record_warnings.append(msg)
            warnings.append(msg)

        records[sat.id] = AssetScopeRecord(
            asset_id=sat.id,
            asset_type="satellite",
            role=role,
            asset_scope=scope,
            scope_source=source,
            reasons=sorted(set(reasons)),
            warnings=record_warnings,
            forbidden_boundary_only_facts=detail_evidence if explicit_scope == ASSET_SCOPE_BOUNDARY_ONLY else [],
        )

    return records, warnings

def asset_scope_report(sc: Scenario,
                       records: Dict[str, AssetScopeRecord],
                       warnings: List[str],
                       demand_profile: DemandProfile) -> dict:
    counts: Dict[str, int] = {}
    for rec in records.values():
        counts[rec.asset_scope] = counts.get(rec.asset_scope, 0) + 1
    return {
        "asset_scope_policy": {
            "detailed_reasons": [
                "target_satellite",
                "attacker_asset",
                "known_owned_ground_station",
                "rogue_or_attacker_satellite",
                "static_internal_security_or_control_model",
                "yaml_link_or_security_model",
                "explicit_modeling_asset_scope",
            ],
            "boundary_only_default": (
                "satellite has public orbital/contact data only and no detailed "
                "link/security/control model"
            ),
            "conservative_demand_fallback_promotes_boundary_satellites_to_detailed": False,
        },
        "counts": counts,
        "warnings": warnings,
        "demand_profile": {
            "conservative": demand_profile.conservative,
            "missing_rule_index_entries": demand_profile.missing_rule_index_entries,
        },
        "assets": {
            asset_id: rec.to_json()
            for asset_id, rec in sorted(records.items())
        },
    }

__all__ = [name for name in globals() if not name.startswith("__")]
