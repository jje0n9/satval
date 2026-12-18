"""Fast structural and input-contract checks; XSB regressions run via satval_rules.verify."""
import json
from pathlib import Path
import pytest
from satval_rules.inspect import inspect,index_document,validate_static_scope,contract_gaps
from satval_input_generator.rules import index_rules_text,build_demand_profile,extract_primitive_predicates_from_rules
from satval_project import import_project,load_project
from satval_web.physical import project_links

ROOT=Path(__file__).resolve().parents[1]
RULES=(ROOT/'SatVAL_rules.P').read_text(encoding='utf-8')

def test_complete_production_rule_graph_has_no_missing_dependency_or_actor():
    report=inspect(RULES)
    for key in ('undeclared_signatures','unproduced_dependencies','unbound_head_variables','structurally_unreachable_heads','unused_derived_declarations'):
        assert report[key]==[],(key,report[key])
    assert report['technique_ids']==134
    assert all(edge['technique'] != 'DE-0005' for edge in report['edges'])

def test_bundled_index_matches_selected_rule_file_exactly():
    assert json.loads((ROOT/'satval_input_generator/rule_index_SatVAL_rules.json').read_text())==index_document(RULES)

def test_default_runtime_demand_index_follows_new_guards():
    profile=build_demand_profile('attackGoal(replayCmd(a,radio)).',index_rules_text(RULES),extract_primitive_predicates_from_rules(RULES))
    demanded={x.key for x in profile.demanded_predicates}
    assert 'replayContextAllowed/2' in demanded
    assert 'commandEchoOnDownlink/2' in demanded
    assert 'linkPrecedes' in profile.demanded_link_predicates
    assert not profile.missing_rule_index_entries

def test_multi_actor_legacy_fact_ambiguity_is_rejected():
    with pytest.raises(ValueError,match='one attacker'):
        validate_static_scope('attacker(a). attacker(b).')
    validate_static_scope("% attacker(b).\nattacker(a). attackerLocated(a).")
    with pytest.raises(ValueError,match='initialExecution'):
        validate_static_scope('attacker(a). initialExecution(b,node,user).')

def test_current_mode_is_unique_per_entity():
    from satval_rules.contracts import validate_operating_modes
    validate_operating_modes("operatingMode(sat, nominal). operatingMode(radio, safe).")
    validate_operating_modes("operatingMode(sat, 'safe'). operatingMode('sat', safe).")
    with pytest.raises(ValueError, match='conflicting current operating modes'):
        validate_operating_modes("operatingMode('sat', nominal). operatingMode(sat, safe).")

def test_contract_inventory_distinguishes_missing_inputs_from_safety():
    report=contract_gaps('attacker(a). attackGoal(replayCmd(a,radio)).',RULES)
    assert 'replayContextAllowed' in report['missing_contract_types_on_possible_goal_branches']
    assert 'not evidence of safety' in report['note']

def test_native_function_must_match_known_spacecraft_in_static_input():
    model = 'satellite(s). satellite(other). componentOf(adcs,bus). componentOf(bus,s). '
    validate_static_scope(model + 'onboardFunction(s,adcs,pointing).')
    with pytest.raises(ValueError, match='must be a component'):
        validate_static_scope(model + 'onboardFunction(other,adcs,pointing).')

@pytest.mark.parametrize('name,case',[('e01','e01_rf_replay_from_scratch'),('e02','e02_component_cross_sat_linked')])
def test_bundled_dfd_contains_current_example_assumptions(name,case):
    original=import_project(ROOT/f'tests/fixtures/legacy/{case}/static.P',ROOT/f'tests/fixtures/legacy/{case}/scenario.yaml')
    bundled=load_project(ROOT/f'tests/fixtures/legacy/projects/{name}.satval.json')
    assert [s.fact.render() for s in original.facts]==[s.fact.render() for s in bundled.facts]
    assert not original.validate()

def test_physical_dfd_respects_transmitter_receiver_roles():
    p=load_project(ROOT/'tests/fixtures/legacy/projects/e01.satval.json')
    report={'links':[{'from':'red_team','to':'sat_main','direction':'uplink','quality':'frame','link':'linkCapable(red_team,sat_main,uplink,frame)'}]}
    links=project_links(p,report)['flows']
    assert links
    assert {f['source'] for f in links}=={'red_team_sdr_tx'}
    reverse={'links':[{'from':'sat_main','to':'red_team','direction':'downlink','quality':'frame','link':'linkCapable(sat_main,red_team,downlink,frame)'}]}
    assert {f['target'] for f in project_links(p,reverse)['flows']}=={'red_team_sdr_rx'}


def test_pipeline_selects_reviewed_rules_without_default_bypass(monkeypatch):
    import run_pipeline
    from argparse import Namespace
    calls=[]
    monkeypatch.setattr(run_pipeline,'run_step',lambda label,command:calls.append(command))
    run_pipeline.run_mulval(Namespace(mulval_timeout=30,graph_args='-l',docker_image='wilbercui/mulval'),
                           ROOT/'examples/output/input.P',ROOT/'SatVAL_rules.P',ROOT/'examples/output')
    command=calls[0][-1]
    assert ' -r /graphs/SatVAL_rules.P' in command
    assert ' -a ' not in command
