from satval_rules.witness import Term,terms,fresh,unify,subst,WitnessModel
from satval_rules.exhaustive import scoped


def test_unification_rejects_constant_and_repeated_variable_mismatches():
    assert not unify(terms('p(X, X)')[0],terms('p(a, b)')[0],{})
    assert not unify(terms('p(root)')[0],terms('p(user)')[0],{})
    env={}
    assert unify(terms('p(X, satellite)')[0],terms('p(radio, Y)')[0],env)
    assert subst(terms('q(X, Y)')[0],env).render()=='q(radio, satellite)'


def test_anonymous_occurrences_are_fresh_named_underscore_is_shared():
    ts=fresh(terms('p(_, _, _Role), q(_Role)'),'t')
    assert ts[0].args[0]!=ts[0].args[1]
    assert ts[0].args[2]==ts[1].args[0]


def test_grounding_preserves_join_identity():
    source='''primitive(seed(_node)). primitive(link(_a,_b)).
derived(reached(_node)). derived(goal(_node)).
interaction_rule((reached(X) :- seed(X)),rule_desc('Helper start',1)).
interaction_rule((goal(Y) :- reached(X), link(X,Y)),rule_desc('Helper end',1)).'''
    m=WitnessModel(source);w=m.rule_witness(2)
    assert w['status']=='witness'
    assert w['body'][0].split('(')[1].rstrip(')') in w['body'][1]
    assert len(w['facts'])==2 and all(not f.startswith('reached(') for f in w['facts'])


def test_missing_producer_and_unfounded_cycle_do_not_get_seeded():
    source='''derived(a(_node)). derived(b(_node)).
interaction_rule((a(X) :- b(X)),rule_desc('Helper one',1)).
interaction_rule((b(X) :- a(X)),rule_desc('Helper two',1)).'''
    assert WitnessModel(source).rule_witness(1)['status']!='witness'


def test_context_is_inserted_without_changing_original_arguments():
    assert scoped(terms('execCode(node, user)')[0],'case_1')=='sv_execCode(case_1, node, user)'
