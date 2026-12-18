"""Human-facing goal presets; these select conclusions, never assert success."""
GOAL_TEMPLATES = [
    dict(id='modifyOnBoardValues', label='탑재 값 변경', description='대상 구성요소의 설정·명령값을 변경할 수 있는지 확인합니다.', arguments=['attacker','target']),
    dict(id='injectMaliciousCode', label='악성 코드 주입', description='대상에 악성 코드를 주입할 수 있는지 확인합니다. 코드 실행과는 별개의 목표입니다.', arguments=['attacker','target']),
    dict(id='compromiseBootMem', label='부트 메모리 침해', description='대상의 부트 메모리를 침해할 수 있는지 확인합니다.', arguments=['attacker','target']),
    dict(id='disableEncryption', label='암호화 기능 비활성화', description='대상의 암호화 기능을 비활성화할 수 있는지 확인합니다.', arguments=['attacker','target']),
    dict(id='modifyAuth', label='인증 설정 변경', description='대상의 인증 설정을 변경할 수 있는지 확인합니다.', arguments=['attacker','target']),
    dict(id='disruption', label='기능 중단', description='대상의 기능 중단을 도출할 수 있는지 확인합니다.', arguments=['target']),
    dict(id='degradation', label='성능 저하', description='대상의 성능 저하를 도출할 수 있는지 확인합니다.', arguments=['target']),
    dict(id='denial', label='서비스 거부', description='대상에 대한 서비스 거부 결과를 도출할 수 있는지 확인합니다.', arguments=['target']),
]


def selected_goal(project, target, goal_kind, attacker=None):
    from .prolog import Fact
    template=next((t for t in GOAL_TEMPLATES if t['id']==goal_kind), None)
    if template is None: raise ValueError('지원하지 않는 공격 목표입니다.')
    if target not in {n['id'] for n in project.graph()['nodes']}:
        raise ValueError('목표 요소가 존재하지 않습니다.')
    if 'attacker' in template['arguments']:
        actors={s.fact.arguments[0] for s in project.facts if s.fact.signature=='attacker/1'}
        if attacker not in actors: raise ValueError('모델에 선언된 공격자를 선택하세요.')
    return Fact(template['id'], [attacker if role=='attacker' else target for role in template['arguments']]).render()
