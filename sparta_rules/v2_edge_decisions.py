"""Original twelve natural-graph edges reviewed against executable v2 rules.

This registry records both implemented conditional paths and deliberate gaps.
It does not treat an L attack scenario as proof of real spacecraft compromise.
"""

# status, needed result, possible bridge, static.P implication, evidence review
REVIEW = {
    "E137": ("L 조건부 규칙 연결", "키를 담은 방출에서 복원한 인증 자료", "IA-0005.01 관측과 인증 처리 흐름에서 recoveredKey를 생성", "기존 측면 채널 관측과 authProcessorFor 재사용", "원문의 복원 가능성을 L 결과로 분리했다. 방출을 관측했다는 사실만으로 실제 키 복원이 보장되지는 않는다."),
    "E139": ("L 조건부 규칙 연결", "측면 채널 분석에서 복원한 키 자료", "EX-0015의 EM 분석 결과를 일반 추론과 구분하여 recoveredKey 생성", "기존 EM 관측과 authProcessorFor 재사용", "원문의 키 자료 누출 가지를 L 결과로 모델링했다. 일반 side_channel_inference는 키 확보로 승격하지 않는다."),
    "E140": ("흐름 범위 결합 완료", "획득한 키가 이동 대상의 인증 경로에 유효함", "RD의 attackerKeyForFlow와 같은 인증 상향링크 및 C and DH 탑재체 명령 흐름을 LM에서 결합", "키 사용 범위를 복원 결과에 보존하고 기존 DFD 흐름을 재사용", "우주선이 인정하는 암호 자료를 이용한 LM 대안 경로를 추가했다. 일반 attackerKeyMaterial만으로 모든 서비스에 접근하지 않는다."),
    "E169": ("동일 자료 재분류", "REC-0003.04에서 확보한 자격이 실제 인증 키 또는 카운터임", "일반 valid_credentials와 별도로 credential_key 자료를 식별해 RD-0003.02에 전달", "기존 stores credential_key와 attackerDataCopy 재사용 가능", "REC 원문은 TT&C 인증 키와 카운터를 명시한다. 이전에 비밀번호나 토큰으로만 취급한 사유는 틀렸다. 동일 사본을 별도 공격 단계로 중복 계산하지 않아야 한다."),
    "E171": ("흐름 범위 결합 완료", "획득한 키가 같은 우주선 명령 흐름에 유효함", "RD의 attackerKeyForFlow와 공격자 송신기 및 같은 상향링크를 PER에서 결합", "기존 키 복원 결과와 link 재사용. 키 갱신이나 폐기 여부는 확인 불가", "PER 원문의 암호 키 지속 접근 가지를 L로 추가했다. Sat 단위 키 사실만으로 지상 로그인 권한을 만들지 않는다."),
    "E172": ("분석 결과 필요", "전력 흔적의 키 비트가 사용 가능한 자료로 충분히 복원됨", "부분 키 추론과 사용 가능한 키 복원을 다른 결과로 둔 뒤 RD에 연결", "기존 전력 관측 재사용. 충분한 복원은 static.P가 아닌 후속 분석 결과", "원문은 많은 흔적으로 키 비트를 복원한다고 한다. 일부 비트를 곧바로 완전한 유효 키로 승격할 수 없다."),
    "E173": ("L 조건부 규칙 연결", "전자기 분석으로 복원한 키", "EXF-0002.02 recoveredKey에서 RD-0003.02 attackerKeyForFlow로 연결", "기존 EM 관측과 authProcessorFor 재사용", "원문은 키 복원을 명시한다. 실제 복원 성공은 보장되지 않아 L 가지로 표현한다."),
    "E174": ("분석 결과 필요", "시간 차이에서 사용 가능한 비밀 자료가 복원됨", "선택 입력과 반복 측정을 키 비트 추론 및 완전한 키 복원 단계로 구분", "기존 상하향 관측과 공격자 송신 자원 재사용 가능. 복원 결과는 파생 상태", "원문은 민감한 루틴에서 비밀의 비트를 추론한다고 한다. 타이밍 관측만으로 키 사본을 만들 수 없다."),
    "E175": ("L 조건부 규칙 연결", "근접 누출에서 복원한 정보가 키임", "EXF-0005 recoveredKey에서 RD-0003.02 attackerKeyForFlow로 연결", "기존 근접 관측과 인증 처리 흐름 재사용", "원문의 키 복원 결과만 L OR 가지로 분리했다. 표나 탑재체 자료 관측은 키로 취급하지 않는다."),
    "E232": ("완전한 PDU 조건부 연결", "하향 명령 에코가 수락된 상향 명령의 완전한 사본임", "EXF-0003.02의 full command echo 결과를 EX-0001.01의 capturedTraffic에 연결", "기존 carries와 records를 사용해 accepted_command_pdu 및 원 상향 Flow ID 명시", "일반 상태 이벤트는 재생 가능한 명령이 아니다. DFD에 완전 PDU 전달과 기록 대응이 있을 때만 연결된다."),
    "E297": ("모듈별 AND 연결 완료", "서로 다른 소프트웨어 모듈 둘이 오염 패키지를 로드하고 공유 버스로 협력함", "IA-0001.02의 compromisedSoftwareModule을 모듈별로 만들고 DE-0012에서 두 결과를 결합", "기존 모듈과 패키지 전달 흐름 재사용", "단일 오염 플래그로 DE를 성립시키던 규칙을 제거했다. 서로 다른 두 모듈과 공유 버스가 필요하다."),
    "X001": ("L 버스 흐름 가지 연결", "결함 시도 대상이 버스 중재 기능과 실제 내부 명령 흐름에 해당함", "EX-0005.01의 busSequenceAltered에서 IMP-0011의 순서 변경으로 연결", "기존 func와 flow를 사용하되 bus_arbitration 기능 선택 필요", "도구와 디버그 접근만으로 hardwareEffect를 만들던 규칙을 제거했다. 버스 중재 문제의 실제 발생은 알 수 없어 L 공격 시나리오로만 표시한다."),
}
