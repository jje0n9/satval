from dataclasses import dataclass
from datetime import datetime
from typing import List, Tuple

@dataclass(frozen=True)
class Node:
    label: str
    ntype: str   # OR / AND / LEAF
    is_fact: int


@dataclass(frozen=True)
class TimeWindow:
    start: datetime
    end: datetime

    def duration_seconds(self) -> float:
        return max(0.0, (self.end - self.start).total_seconds())


@dataclass(frozen=True)
class LinkTimeInfo:
    """Timing details for one link from time_analysis.json."""
    from_: str
    to: str
    dir_: str
    qual: str
    windows: List[TimeWindow]
    total_duration_sec: float


@dataclass
class TimeAnalysis:
    """Complete time_analysis.json structure."""
    horizon_seconds: float
    period_start: datetime
    period_end: datetime
    links: List[LinkTimeInfo]
    multi_pass: List[dict]
    temporal_crosslink_steps: List[dict]
    gs_uplink_overlap_opportunities: List[dict]
    assume_all_visible: bool = False


# ─────────────────────────────────────────────


LinkKey = Tuple[str, str, str, str]
LinkReq = Tuple[str, str]
