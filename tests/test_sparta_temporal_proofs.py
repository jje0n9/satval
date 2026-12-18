"""A later result contact is necessary for a replay result path."""

from sparta_rules.audit_temporal_proofs_v2 import ordered_pair


def test_replay_result_requires_later_contact():
    assert ordered_pair(["2026-05-14T07:20:00+00:00"],
                        ["2026-05-14T07:15:00+00:00"]) is None
    assert ordered_pair(["2026-05-14T07:20:00+00:00"],
                        ["2026-05-14T07:20:00+00:00"]) is None


def test_replay_result_can_use_later_pass():
    assert ordered_pair(["2026-05-14T07:15:00+00:00"],
                        ["2026-05-14T07:20:00+00:00"]) == (
                            "2026-05-14T07:15:00+00:00", "2026-05-14T07:20:00+00:00")
