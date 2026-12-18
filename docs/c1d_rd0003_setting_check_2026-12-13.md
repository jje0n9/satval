# C1-D 공격자 도구 설정과 규칙 연결 확인

## 설정 변경

- 원본 `examples/projects/c1-d.satval-v2.json`은 유지했다.
- 검증용 복사본 `examples/projects/c1-d-acidrain-assumption.satval-v2.json`의 공격자 가정에 `acidrain_payload`를 초기 보유 `exploit_tool`로 추가했다. 생성된 사실은 `initialControl(acidrain_payload,exploit_tool)`이다.
- 근거: Slowik, *Reviewing the 2022 KA-SAT incident*, 16쪽 SPARTA 대응표는 공격자가 AcidRain을 개발했고, 이를 도구·스크립트와 함께 KA-SAT 관리 인프라에 준비했다고 기술한다. 해당 자료는 정확한 획득 경로·시각이나 계정별 쓰기 권한을 밝히지 않는다. 따라서 복사본의 초기 보유 설정은 이 사건을 재구성하는 명시적 시나리오 가정이다.
- 논문: https://virusbulletin.com/uploads/pdf/conference/vb2024/papers/Reviewing-the-2022-KA-SAT-incident-and-implications-for-distributed-communication-environments.pdf#page=16

## 현재 v2 규칙으로 실제 XSB 검증

| 항목 | 원본 | AcidRain 자원 복사본 |
| --- | --- | --- |
| LM-0007 지상망 이동 `groundLateralReach(turin_vpn,modem_management)` | 도출 | 도출 |
| IA-0007 지상 서비스 접근 `groundFoothold(modem_management,customer_modem)` | 도출 | 도출 |
| RD-0003 도구 능력 `cyberCapability(acidrain_payload,exploit_tool)` | 미도출 | 도출 |
| RD-0004.02 `payloadStaged(_,_)` | 미도출 | 미도출 |
| EX-0010.02 와이퍼 효과 | 미도출 | 미도출 |
| 후보 IMP-0010 | 미도출 | 미도출 |

기존 RD-0004.02 두 규칙은 모두 `groundWriteAccess(Service,Sat)`를 요구한다. 해당 helper도 `groundRole(Station,Sat,Role)`를 요구한다. 현재 C1-D DFD에는 위성이 없으므로 이 지상국 임무 관계가 나오지 않는다. IA-0007 결과를 `groundFoothold(modem_management,customer_modem)`로 통일한 뒤에도 `groundWriteAccess`는 나오지 않는다. 검증 전용으로 관리 서비스에 쓰기 범위 사실을 추가해도 `payloadStaged`는 도출되지 않았다. 관리 서비스 접근 사실만으로 쓰기 권한이나 페이로드 준비 결과를 자동 도출하는 규칙은 정당화되지 않는다.

Slowik 논문 15쪽은 FTP 서비스 접근과 관리망의 스크립트·바이너리 도구를 기술하고, 16쪽은 RD-0004.02에 해당하는 실제 준비 행위를 명시한다. 후속 규칙을 설계할 근거는 있으나 어떤 서비스에 어떤 권한으로 올렸는지는 구분해야 한다. Viasat의 사건 설명은 정상 업데이트 절차가 이번 공격에 사용되거나 침해되었다는 증거를 확인하지 못했다고 한다.

RD-0004.02를 연결하더라도 현재 EX-0010.02 V2-0250은 `malwareInstalled(Sat)`와 `stores(Store,payload_science,Sat)`를 동시에 요구한다. C1-D의 대상은 가입자 모뎀이므로 과학 데이터 저장 사실을 덧붙여 통과시키는 방식은 맞지 않다. 와이퍼의 대상과 전달 결과를 반영하는 별도 검토가 필요하다.

검증 명령: `python -m sparta_rules.verify_c1d_rd0003` (네트워크 차단 로컬 XSB 컨테이너). 결과: 3개 조건, 26개 단언 통과. 상세 결과는 `outputs/01a230a3-292e-7120-9d10-c47b92441870/c1d_rd0003_verification/report.json`에 있다.
