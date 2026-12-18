"SPARTA updater helper"

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional
from enum import Enum


class Tactic(Enum):
    "SPARTA updater helper"
    REC = "REC"    # Reconnaissance
    RD  = "RD"     # Resource Development
    IA  = "IA"     # Initial Access
    EX  = "EX"     # Execution
    PER = "PER"    # Persistence
    DE  = "DE"     # Defense Evasion
    LM  = "LM"     # Lateral Movement
    EXF = "EXF"    # Exfiltration
    IMP = "IMP"    # Impact


class DiffStatus(Enum):
    COVERED  = "covered"
    NEW      = "new"
    MODIFIED = "modified"
    EXCLUDED = "excluded"



@dataclass
class SubTechnique:
    id: str               # "EX-0001.01"
    name: str             # "Valid Command Replay"
    description: str


@dataclass
class RiskScores:
    high_l: int           # likelihood (1-5)
    high_i: int           # impact (1-5)
    med_l: int
    med_i: int
    low_l: int
    low_i: int


@dataclass
class Technique:
    id: str               # "EX-0001"
    name: str             # "Replay"
    tactic: Tactic
    description: str
    sub_techniques: list[SubTechnique] = field(default_factory=list)
    risk_scores: Optional[RiskScores] = None
    last_modified: Optional[str] = None
    countermeasures: list[str] = field(default_factory=list)



@dataclass
class ExistingRule:
    "SPARTA updater helper"
    head_predicate: str     # "replayCmd"
    head_args: list[str]    # ["Att", "Comp"]
    body_predicates: list[str]  # ["canUseRFTransmitter", "canCaptureUplinkFrames", ...]
    rule_desc_text: str     # "EX 0001 01 Command replay using..."
    sparta_id: Optional[str]
    confidence: float       # 0.0-1.0
    line_start: int
    line_end: int
    raw_text: str


@dataclass
class SectionInfo:
    "SPARTA updater helper"
    tactic: Tactic
    header_line: int
    first_rule_line: int
    last_rule_line: int


@dataclass
class PredicateInfo:
    name: str               # "replayCmd"
    arity: int              # 2
    kind: str               # "primitive" | "derived"
    arguments: tuple[str, ...] = ()


@dataclass
class ParsedRulesFile:
    "SPARTA updater helper"
    primitives: list[PredicateInfo]
    derived: list[PredicateInfo]
    tabled: list[tuple[str, int]]
    rules: list[ExistingRule]
    sections: list[SectionInfo]
    sparta_id_to_rules: dict[str, list[ExistingRule]]  # "EX-0001.01" → [rules]
    raw_text: str
    source_path: Optional[Path] = None

    @property
    def is_v2(self) -> bool:
        return any(line.startswith("% V2-") for line in self.raw_text.splitlines())


# ── Diff ──────────────────────────────────────────────────────

@dataclass
class DiffItem:
    technique: Technique
    status: DiffStatus
    existing_rules: list[ExistingRule]
    reason: str
    missing_subs: list[str] = field(default_factory=list)


@dataclass
class DiffReport:
    new_techniques: list[DiffItem]
    modified_techniques: list[DiffItem]
    covered_techniques: list[DiffItem]
    excluded_techniques: list[DiffItem]
    coverage_by_tactic: dict[str, dict[str, int]]  # {"EX": {"covered": 10, "new": 2, ...}}

    @property
    def actionable_techniques(self) -> list[DiffItem]:
        "SPARTA updater helper"
        result = list(self.new_techniques) + list(self.modified_techniques)
        for item in self.covered_techniques:
            if item.missing_subs:
                result.append(item)
        return result


# ── Affected-Technique Detection ─────────────────────────────

@dataclass
class AffectedTechnique:
    "SPARTA updater helper"
    technique_id: str                     # "EX-0005.02"
    technique_name: str                   # "Abuse HW Command"
    affected_rules: list[ExistingRule]
    anchor_predicates: set[str]
    matched_body_predicates: set[str]
    detection_signal: str                 # "direct" | "slot_compatible" | "direct+slot_compatible"
    family_name: Optional[str]
    confidence: float



@dataclass
class SubTechDecision:
    "SPARTA updater helper"
    technique_id: str
    sub_id: str
    handle_individually: bool
    reason: str
    distinct_primitives: list[str]


@dataclass
class GeneratedRule:
    technique_id: str
    prolog_text: str
    new_primitives: list[str]
    new_derived: list[str]
    new_tabled: list[str]
    target_section: Tactic
    validation_errors: list[str]
    sub_decisions: list[SubTechDecision]



@dataclass(frozen=True)
class CandidateBodySlot:
    "SPARTA updater helper"
    name: str
    arity: int               # arity
    score: float
    reasons: tuple[str, ...]


class ReviewAction(Enum):
    "SPARTA updater helper"
    ACCEPT = "accept"
    EDIT   = "edit"
    SKIP   = "skip"


@dataclass
class ReviewedRule:
    "SPARTA updater helper"
    original: GeneratedRule
    action: ReviewAction
    final_prolog: str
    final_primitives: list[str]
    final_derived: list[str]
    final_tabled: list[str]


@dataclass
class AssessmentResult:
    "SPARTA updater helper"
    technique_id: str
    needs_update: bool
    reason: str


@dataclass
class CrossReference:
    "SPARTA updater helper"
    source_technique_id: str
    source_technique_name: str     # "Flooding"
    source_sub_id: Optional[str]
    matched_keywords: list[str]
    evidence_sentences: list[str]


@dataclass
class RuleSummary:
    "SPARTA updater helper"
    sparta_id: str                 # "EX-0013"
    head: str                      # "floodCommands(Att,Comp)"
    body_predicates: list[str]     # ["replayCmd", "componentOf", "reconMissionInfo"]
    description: str = ""


@dataclass
class ApplyResult:
    "SPARTA updater helper"
    backup_path: str
    inserted_count: int
    new_primitives_added: list[str]
    new_derived_added: list[str]
    new_tabled_added: list[str]
