# C1-D 지상망 LM-0007 → IA-0007 연결 검토

## 입력과 의미

C1-D 웹 예시의 시작 요소는 `turin_vpn`, 다음 지상 요소는 `modem_management`이다. DFD에 `flow(management_session,turin_vpn,modem_management)`가 있고, 공격자 가정에서 `vpn_login` 자격의 소유, `turin_vpn` 로그인 범위, 해당 로그인으로 접근 가능한 `modem_management` 범위를 선택했다. 이 입력으로 생성한 `static.P`의 SHA-256은 `f935ae82b50a8b69c360ec4670a8bd5262f7795f363817438acee2a5dc723016`이다.

Viasat 사건 설명은 VPN 장비 설정 오류를 이용한 지상망 침입, 신뢰 관리망 내부 이동, 가입자 모뎀에 대한 관리 명령 실행을 기록한다. 현재 C1-D 웹 예시의 **초기 유효 자격 보유**와 **계정별 세션 범위**는 사건 원문에 확정된 계정 정책이 아니라 분석자 입력이다. 이 가정이 빠지면 아래 LM 및 IA 결론도 나오지 않아야 한다. 출처: [Viasat KA-SAT 사건 개요](https://www.viasat.com/perspectives/corporate/2022/ka-sat-network-cyber-attack-overview/), [C1-D 프로젝트](../examples/projects/c1-d.satval-v2.json).

## 규칙 분리

| 단계 | 결과 | 규칙 | 의미 |
| --- | --- | --- | --- |
| 자격 보유 | `attackerControls(vpn_login,credential)` | V2-0001 | 선택한 초기 자격이 실제 공격자 가정에서 나옴 |
| 로그인 | `authenticatedAt(vpn_login,turin_vpn)` | V2-0570 | 선택한 Entry에 같은 자격의 `login` 범위가 있음 |
| 세션 이동 | `groundCredentialMove(turin_vpn,modem_management)` | V2-0573 | 허용된 세션 범위와 방향 있는 지상 DFD 흐름이 모두 있음 |
| LM-0007 | `groundLateralReach(turin_vpn,modem_management)` | V2-0575 | 자격을 쓴 지상망 측면 이동 |
| IA-0007 지상 사례 | `groundFoothold(modem_management,customer_modem)` | V2-0576 | 가입자 모뎀을 대상으로 하는 관리 서비스에 접근 |

V2-0574는 직접 DFD 흐름 대신 계산된 지상 `link`를 사용하는 이동 대안이다. 두 이동 대안 모두 `groundSessionScope`를 요구한다. 따라서 DFD 화살표 하나로 로그인이나 이동 결과가 나오지 않는다. 후속 요소에 다른 자격으로 재로그인하는 경우는 V2-0572에서 분리한다. LM-0007의 자격·게이트웨이 이동 근거는 [SPARTA LM-0007](https://sparta.aerospace.org/technique/LM-0007/)이다.

기존 V2-0207은 위성 임무의 `lateralReach(Sat,Service)` 결론을 유지하면서 로그인 세션을 거친 이동을 받는다. 기존 IA-0007 V2-0427도 그대로 남아 위성 임무에서 `lateralReach(Sat,Service)`를 받는다. 목적지에서 직접 로그인하던 원래 V2-0207의 경로는 V2-0577로 보존했다. 사용되지 않던 VPN 전용 V2-0566은 제거했다.

## 왜 C1-D에는 별도 IA 결과가 필요한가

C1-D의 공격 경로를 그린 DFD에는 위성 요소가 없다. 따라서 `lateralReach(Sat,Service)`의 `Sat`과 기존 위성 임무용 IA-0007이 요구하는 `groundRole(Station,Sat,Role)`에 매칭할 사실도 없다. V2-0576은 같은 `groundFoothold/2`를 사용해 첫 번째 인자를 접근한 지상 관리 서비스, 두 번째 인자를 명령 데이터 경로가 향하는 가입자 단말로 묶는다. 이 결과는 위성 자체에 대한 접근을 뜻하지 않는다.

이 지상 사례의 IA-0007 분류는 낮은 확신도 **L**이다. 현재 [SPARTA IA-0007](https://sparta.aerospace.org/technique/IA-0007/)의 설명은 지상 시스템 침해가 우주선에 대한 첫 실행 경로를 제공한다고 설명한다. C1-D의 공개 사실은 지상 관리망과 가입자 모뎀에 관한 것이므로, V2-0576은 **우주선 침해나 명령 권한을 뜻하지 않는다**.

## 검증과 남은 경계

- `python -m sparta_rules.verify_v2`: 61개 사례, 226개 XSB 단언 모두 통과. 기존 위성 임무의 직접 로그인 및 `LM-0007 → IA-0007`도 유지.
- `python -m sparta_rules.verify_c1d_ground`: 실제 C1-D 웹 프로젝트에서 다시 생성한 `static.P`로 6개 사례, 68개 XSB 단언 모두 통과. 초기 자격, 로그인 범위, 세션 범위, 관리망 DFD 흐름 중 하나가 빠지면 지상 이동과 IA 결과가 나오지 않는다. 모뎀을 향한 명령 데이터 경로가 빠지면 LM은 유지되지만 IA의 대상별 발판은 나오지 않는다.
- C1-D에서 `groundFoothold(modem_management,customer_modem)`는 도출되지만 `groundFoothold(modem_management,turin)`, 관리망 명령 권한, RD-0004.02의 `payloadStaged(_,_)`는 도출되지 않는다.
