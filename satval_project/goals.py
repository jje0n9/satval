"""Human-facing goal presets; these select conclusions, never assert success."""
GOAL_TEMPLATES = [
    dict(id='modifyOnBoardValues', label='Modify onboard values', description='Check whether configuration or command values can be changed on the target component.', arguments=['attacker','target']),
    dict(id='injectMaliciousCode', label='Inject malicious code', description='Check whether malicious code can be injected into the target. This is separate from code execution.', arguments=['attacker','target']),
    dict(id='compromiseBootMem', label='Compromise boot memory', description='Check whether the target boot memory can be compromised.', arguments=['attacker','target']),
    dict(id='disableEncryption', label='Disable encryption', description='Check whether encryption can be disabled on the target.', arguments=['attacker','target']),
    dict(id='modifyAuth', label='Modify authentication', description='Check whether the target authentication settings can be changed.', arguments=['attacker','target']),
    dict(id='disruption', label='Disrupt function', description='Check whether disruption of the target function can be derived.', arguments=['target']),
    dict(id='degradation', label='Degrade performance', description='Check whether degradation of the target can be derived.', arguments=['target']),
    dict(id='denial', label='Deny service', description='Check whether denial of service to the target can be derived.', arguments=['target']),
]


def selected_goal(project, target, goal_kind, attacker=None):
    from .prolog import Fact
    template=next((t for t in GOAL_TEMPLATES if t['id']==goal_kind), None)
    if template is None: raise ValueError('Unsupported attack goal.')
    if target not in {n['id'] for n in project.graph()['nodes']}:
        raise ValueError('Target element does not exist.')
    if 'attacker' in template['arguments']:
        actors={s.fact.arguments[0] for s in project.facts if s.fact.signature=='attacker/1'}
        if attacker not in actors: raise ValueError('Select an attacker declared in the model.')
    return Fact(template['id'], [attacker if role=='attacker' else target for role in template['arguments']]).render()
