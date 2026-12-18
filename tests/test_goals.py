from pathlib import Path
import pytest
from satval_project import import_project, load_project
from satval_project.goals import GOAL_TEMPLATES
from satval_rules.inspect import parse
from satval_web.editor import edit
from satval_web.templates import space_example

ROOT=Path(__file__).resolve().parents[1]


@pytest.mark.parametrize('template',GOAL_TEMPLATES,ids=lambda t:t['id'])
def test_selected_goal_is_declared_roundtrips_target_and_does_not_add_capabilities(template,tmp_path):
    p=space_example()
    before=[s.fact.render() for s in p.facts]
    updated=edit(p,dict(type='target',id='obc',goal_kind=template['id'],attacker='red_team'))
    assert [s.fact.render() for s in updated.facts]==before
    parsed,_=parse((ROOT/'SatVAL_rules.P').read_text(encoding='utf-8'))
    assert (template['id'],len(template['arguments'])) in {(d.name,d.arity) for d in parsed.derived}
    export=updated.export_inputs(tmp_path)
    restored=import_project(export['static'],export['scenario'])
    assert restored.goals==updated.goals
    assert restored.analysis['target_ids']==['obc']


def test_goal_selection_rejects_non_actor_and_keeps_advanced_goals():
    p=space_example()
    with pytest.raises(ValueError,match='attacker'):
        edit(p,dict(type='target',id='obc',goal_kind='modifyOnBoardValues',attacker='ttc'))
    with pytest.raises(ValueError,match='Unsupported'):
        edit(p,dict(type='target',id='obc',goal_kind='made_up',attacker='red_team'))
    e02=load_project(ROOT/'tests/fixtures/legacy/projects/e02.satval.json')
    goal=e02.goals[0].arguments[0]
    updated=edit(e02,dict(type='target',id='target_payload_gateway',goal=goal))
    assert updated.goals==e02.goals
