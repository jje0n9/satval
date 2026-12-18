from dataclasses import dataclass
from datetime import datetime
from typing import Iterable, List, Tuple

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
    step_seconds: float = 0.0

    def covered_seconds(self, windows: Iterable[TimeWindow]) -> float:
        """Estimate time covered by sampled windows; a sample represents half a step on each side."""
        half_step = self.step_seconds / 2
        intervals = sorted(
            (max(0.0, (w.start - self.period_start).total_seconds() - half_step),
             min(self.horizon_seconds, (w.end - self.period_start).total_seconds() + half_step))
            for w in windows if w.end >= w.start
        )
        covered = 0.0
        previous_end = 0.0
        for start, end in intervals:
            covered += max(0.0, end - max(start, previous_end))
            previous_end = max(previous_end, end)
        return covered

    def link_seconds(self, links: Iterable[LinkTimeInfo]) -> float:
        sampled_windows = []
        elapsed = 0.0
        for link in links:
            if self.step_seconds and link.windows:
                sampled_windows.extend(link.windows)
            else:
                # Older reports may contain only a duration, without a sampling grid.
                elapsed += link.total_duration_sec
        return min(self.horizon_seconds, elapsed + self.covered_seconds(sampled_windows))


# ─────────────────────────────────────────────


LinkKey = Tuple[str, str, str, str]
LinkReq = Tuple[str, str]
