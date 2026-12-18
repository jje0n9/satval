# SatVAL input generator models.
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, List, Dict

from .constants import *
from .antenna import AntennaConfig

@dataclass
class TimeConfig:
    start: datetime
    end: datetime
    step_s: int

@dataclass
class PredicateSig:
    name: str
    arity: Optional[int] = None

    @property
    def key(self) -> str:
        return f"{self.name}/{self.arity}" if self.arity is not None else self.name

@dataclass
class RuleIndexEntry:
    head: PredicateSig
    body: List[PredicateSig] = field(default_factory=list)
    link_demands: List[str] = field(default_factory=list)
    rule_id: Optional[str] = None

@dataclass
class DemandProfile:
    goal_predicates: List[PredicateSig]
    demanded_predicates: List[PredicateSig]
    demanded_link_predicates: List[str]
    missing_rule_index_entries: List[str]
    conservative: bool

    def to_json(self) -> dict:
        return {
            "goal_predicates": [p.key for p in self.goal_predicates],
            "demanded_predicates": [p.key for p in self.demanded_predicates],
            "demanded_link_predicates": self.demanded_link_predicates,
            "missing_rule_index_entries": self.missing_rule_index_entries,
            "conservative": self.conservative,
            "note": (
                "Conservative demand only affects generated opportunity breadth; "
                "it must not promote boundary_only satellites to detailed."
            ),
        }

@dataclass
class AssetScopeRecord:
    asset_id: str
    asset_type: str
    role: str
    asset_scope: str
    scope_source: str
    reasons: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    forbidden_boundary_only_facts: List[str] = field(default_factory=list)

    def to_json(self) -> dict:
        return {
            "asset_id": self.asset_id,
            "asset_type": self.asset_type,
            "role": self.role,
            "asset_scope": self.asset_scope,
            "scope_source": self.scope_source,
            "reasons": self.reasons,
            "warnings": self.warnings,
            "forbidden_boundary_only_facts": self.forbidden_boundary_only_facts,
        }

@dataclass
class BoundarySource:
    source_fact: str
    boundary_assets: List[str]

@dataclass
class BoundaryFact:
    boundary_fact_id: str
    predicate: str
    abstract_fact: str
    abstract_signature: str
    sources: List[BoundarySource]
    provenance: str = "phase14_host_level_all_witness"
    emitted_to_input: bool = True

@dataclass
class BoundaryWitness:
    witness_id: str
    boundary_fact_id: str
    witness_type: str

@dataclass
class AttCfg:
    id: str
    lat: Optional[float]; lon: Optional[float]; alt_m: Optional[float]
    min_elev_att: float
    min_elev_gs: float

    ul_tx_freq: Optional[str]; ul_tx_pw: Optional[float]
    ul_tx_gain: Optional[float]; ul_tx_bw: Optional[float]
    ul_tx_mod: Optional[str]; ul_tx_wf: Optional[str]

    dl_rx_freq: Optional[str]; dl_rx_gain: Optional[float]
    dl_rx_bw: Optional[float]; dl_rx_nf: Optional[float]
    dl_rx_snr: Optional[float]; dl_rx_cn0: Optional[float]
    dl_rx_mod: Optional[str]; dl_rx_wf: Optional[str]

    dl_tx_freq: Optional[str]; dl_tx_pw: Optional[float]
    dl_tx_gain: Optional[float]; dl_tx_bw: Optional[float]
    dl_tx_mod: Optional[str]; dl_tx_wf: Optional[str]
    antenna: Optional[AntennaConfig] = None

@dataclass
class GSCfg:
    id: str
    lat: Optional[float]; lon: Optional[float]; alt_m: float

    ul_tx_freq: Optional[str]; ul_tx_pw: Optional[float]
    ul_tx_gain: Optional[float]; ul_tx_bw: Optional[float]
    ul_tx_mod: Optional[str]; ul_tx_wf: Optional[str]

    dl_rx_gain: Optional[float]; dl_rx_bw: Optional[float]
    dl_rx_nf: Optional[float]; dl_rx_snr: Optional[float]; dl_rx_cn0: Optional[float]
    dl_rx_mods: Optional[List[str]]; dl_rx_wfs: Optional[List[str]]
    antenna: Optional[AntennaConfig] = None

@dataclass
class SatCfg:
    id: str
    role: str   # ROLE_NORMAL | ROLE_ATTACKER

    ul_rx_freq: Optional[str]; ul_rx_gain: Optional[float]
    ul_rx_bw: Optional[float]; ul_rx_nf: Optional[float]
    ul_rx_snr: Optional[float]; ul_rx_cn0: Optional[float]
    ul_rx_mods: Optional[List[str]]; ul_rx_wfs: Optional[List[str]]

    dl_tx_freq: Optional[str]; dl_tx_pw: Optional[float]
    dl_tx_gain: Optional[float]; dl_tx_bw: Optional[float]
    dl_tx_mods: Optional[List[str]]; dl_tx_wfs: Optional[List[str]]

    ul_tx_freq: Optional[str]; ul_tx_pw: Optional[float]
    ul_tx_gain: Optional[float]; ul_tx_bw: Optional[float]
    ul_tx_mod: Optional[str]; ul_tx_wf: Optional[str]

    # Optional ISL frame compatibility metadata for detailed assets. Boundary-only
    # satellites do not require these private protocol/profile fields.
    trust_domain: Optional[str]
    isl_frame_class: Optional[str]
    isl_protocol: Optional[str]
    isl_auth_domain: Optional[str]
    crosslink_role: Optional[str]

    # Internal diagnostic mapping inferred from static facts. YAML authors do not
    # need to provide component names; generated connectivity facts stay host-level.
    rf_component: Optional[str]

    tle_name: str; tle_l1: str; tle_l2: str
    antenna: Optional[AntennaConfig] = None

    asset_scope: Optional[str] = None
    modeling_role: Optional[str] = None

    @property
    def is_rogue(self) -> bool:
        return self.role == ROLE_ATTACKER

@dataclass
class ISLCfg:
    max_km: float = 5000.0
    check_los: bool = True

@dataclass
class LinkWindowFact:
    """Concrete contact window retained for preprocessing diagnostics.

    Window IDs are no longer emitted as MulVAL facts.  They are kept in the
    registry so preprocessing can compile window-level timing evidence into
    compressed logical feasibility facts and time_analysis.json diagnostics.
    """
    wid: str
    frm: str
    to: str
    direction: str
    quality: str
    start: datetime
    end: datetime

@dataclass
class ContactIndexStats:
    contact_index: str
    contact_inference: str = "full"
    contact_hop_bound: Optional[int] = None
    contact_source: Optional[str] = None
    contact_target: Optional[str] = None
    satellite_count: int = 0
    timestep_count: int = 0
    total_pair_count: int = 0
    pair_time_count: int = 0
    candidate_pair_count: int = 0
    exact_distance_check_count: int = 0
    los_check_count: int = 0
    accepted_contact_pair_count: int = 0
    accepted_phys_timestep_count: int = 0
    accepted_frame_timestep_count: int = 0
    grid_cell_count_total: int = 0
    max_grid_cell_count: int = 0
    max_timestep_candidate_pairs: int = 0

    def to_json(self) -> dict:
        return {
            "contact_index": self.contact_index,
            "contact_inference": self.contact_inference,
            "contact_hop_bound": self.contact_hop_bound,
            "contact_source": self.contact_source,
            "contact_target": self.contact_target,
            "satellite_count": self.satellite_count,
            "timestep_count": self.timestep_count,
            "total_pair_count": self.total_pair_count,
            "pair_time_count": self.pair_time_count,
            "candidate_pair_count": self.candidate_pair_count,
            "exact_distance_check_count": self.exact_distance_check_count,
            "los_check_count": self.los_check_count,
            "accepted_contact_pair_count": self.accepted_contact_pair_count,
            "accepted_phys_timestep_count": self.accepted_phys_timestep_count,
            "accepted_frame_timestep_count": self.accepted_frame_timestep_count,
            "grid_cell_count_total": self.grid_cell_count_total,
            "max_grid_cell_count": self.max_grid_cell_count,
            "max_timestep_candidate_pairs": self.max_timestep_candidate_pairs,
        }

@dataclass
class Scenario:
    time: TimeConfig
    freq_map: Dict[str, float]
    att: AttCfg
    gs: Optional[GSCfg]
    sats: List[SatCfg]
    sidelobe_db: float
    gs_att_max_km: Optional[float]
    require_both: bool
    isl: ISLCfg

    @property
    def att_id(self) -> str:
        return self.att.id

    @property
    def gs_id(self) -> Optional[str]:
        return self.gs.id if self.gs else None

    @property
    def normal_sats(self) -> List[SatCfg]:
        return [s for s in self.sats if not s.is_rogue]

    @property
    def rogue_sats(self) -> List[SatCfg]:
        return [s for s in self.sats if s.is_rogue]

__all__ = [name for name in globals() if not name.startswith("__")]
