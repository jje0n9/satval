import pytest

from risk_assessment.labels import _sparta_id_from_rule_label


@pytest.mark.parametrize('label, expected', [
    ('RULE 1 (EX 0014 02 Bus spoofing)', 'EX-0014.02'),
    ('RULE 473 (EX-0012 Scoped operation applies to the supported target function)', 'EX-0012'),
    ('RULE 467 (EX-0009 Reachable vulnerable service grants its actual execution role)', 'EX-0009'),
    ('RULE 1 (REC-0005.04 Eavesdrop)', 'REC-0005.04'),
    ('RULE 1 (EX 0009 Example)', 'EX-0009'),
    ('RULE 1 (EX-0009)', 'EX-0009'),
    ('RULE 1 (Helper EX-0009 supporting predicate)', None),
    ('RULE 1 (Description mentions EX-0009 later)', None),
    ('RULE 1 (EX-00090 Invalid)', None),
])
def test_rule_technique_labels_accept_both_reviewed_formats(label, expected):
    assert _sparta_id_from_rule_label(label) == expected
