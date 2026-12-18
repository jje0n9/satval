import json
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from risk_assessment.io import load_time_analysis, make_assumed_time_analysis
from risk_assessment.models import Node
from risk_assessment.scoring import (
    _duration_for_passes, _visibility_for_dir_qual, compute_path_probability,
)


START = datetime(2026, 1, 1, tzinfo=timezone.utc)
KEY = ("a", "b", "downlink", "frame")


def timestamp(seconds):
    return (START + timedelta(seconds=seconds)).isoformat()


def time_report(tmp_path, spans, step=300):
    windows = [{"start": timestamp(a), "end": timestamp(b)} for a, b in spans]
    report = {
        "period": {"start": timestamp(0), "end": timestamp(43200)},
        "links": [{"from": "a", "to": "b", "direction": "downlink", "quality": "frame",
                   "total_duration_sec": sum(b-a for a, b in spans), "windows": windows}],
    }
    if step is not None:
        report["step_s"] = step
    path = tmp_path / "time.json"
    path.write_text(json.dumps(report), encoding="utf-8")
    return load_time_analysis(str(path))


def link_score(timing):
    nodes = {1: Node("linkCapable(a,b,downlink,frame)", "LEAF", 1)}
    return compute_path_probability([1], nodes, {}, {}, "med", timing)


def test_removing_two_samples_reduces_risk_to_one_third(tmp_path):
    three = time_report(tmp_path, [(600, 900), (1500, 1500)])
    one = time_report(tmp_path, [(600, 600)])
    assert link_score(three) == pytest.approx(900 / 43200)
    assert link_score(one) == pytest.approx(link_score(three) / 3)
    assert _duration_for_passes(KEY, {2}, three) == 300
    assert one.links[0].total_duration_sec == 0  # raw elapsed span is still zero


@pytest.mark.parametrize(("spans", "seconds"), [
    ([(0, 0)], 150), ([(43200, 43200)], 150), ([(0, 43200)], 43200), ([], 0),
])
def test_coverage_stays_inside_analysis_period(tmp_path, spans, seconds):
    timing = time_report(tmp_path, spans)
    assert link_score(timing) == pytest.approx(seconds / 43200)


def test_broad_requirement_does_not_count_same_time_twice(tmp_path):
    timing = time_report(tmp_path, [(600, 600)])
    timing.links.append(replace(timing.links[0], to="c"))
    assert _visibility_for_dir_qual(("downlink", "frame"), timing) == pytest.approx(300 / 43200)


def test_reports_without_a_grid_use_reported_elapsed_time(tmp_path):
    assert link_score(time_report(tmp_path, [(600, 900)], step=None)) == pytest.approx(300 / 43200)
    assert link_score(time_report(tmp_path, [(600, 600)], step=None)) == 0
    assert link_score(make_assumed_time_analysis(43200)) == 1
