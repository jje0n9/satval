# 공격 흐름 시작 말단의 DFD·시나리오 매핑

> 이 문서는 18개 시작 TECH만 검토한 이전 판본이다. 47개 말단 코드와 공통 조건, 전체 경로의 참조 판정은 [SPARTA 공격 흐름의 시작 말단 입력 계약](sparta-leaf-closure.md)을 기준으로 한다.

## 범위와 입력 원칙

현재 [공격 그래프](../tmp/sparta-xlsx-review-20261202/full-graph-audit.json)의 1,250개 경로에 등장하는 **서로 다른 시작 TECH 18종**을 다시 확인했다. 아래는 기존 `ROOTS`를 그대로 승인한 목록이 아니다. 기존 `R01`이 모든 지상 침해에 요구하던 `네트워크 허용 + 알려진 취약점과 exploit 또는 초기 자격`과 `R13`의 역할별 DB read를 설계자의 필수 입력에서 **제거하거나 재검토**했다. 아직 원본 그래프·룰 자체를 수정한 것은 아니므로, 각 항목에서 **설정으로 표현 가능한 말단**과 **선행 TECH 결과나 미해결 조건**을 분명히 구분한다.

시스템 DFD에는 **정상 시스템의 프로세스·저장소·데이터 흐름·경계만** 그린다. 공격자, 공격자 장비, 공격자 소유 위성은 DFD 스텐실로 배치하지 않는다. 분석 시나리오에서 DFD의 Entry 요소/외부 입력 인터페이스, 목표 요소와 IMP, 공격자의 초기 자원, 시간·위치·궤도를 고른다. Entry 선택은 **그 입력면에 접촉하거나 입력을 시도할 수 있다는 출발 가정**이며 해당 요소의 로그인, 실행, 저장소 열람, 명령 수락을 의미하지 않는다. 시스템 DFD와 시나리오에서 계산한 결과를 최종 `static.P`로 합치는 것은 이후 생성 단계다.

**정상 경로는 직접 연결일 필요가 없다.** `user terminal → gateway → queue → ground command`처럼 여러 요소와 방향 있는 데이터 흐름을 지날 수 있다. 아래에서 두 끝점을 화살표로 적은 것은 **경로의 시작과 끝**을 줄여 쓴 것이다. 중간 요소가 데이터를 실제로 전달·변환하는지는 그 기능과 각 구간의 흐름으로 확인한다. DFD 경로가 존재한다는 사실만으로 공격자의 권한 이동이나 악성 내용의 수락을 도출하지 않는다.

표의 열은 요청한 순서 그대로다: **시작 말단 사실 → 구체적인 대상 요소 → [MS-TMT Space Template](https://github.com/Hanjan-inSANE/MS-TMT-Space-Template)의 스텐실 → 필요한 property/출처**. `DFD`는 설계자가 구성도에서 정하는 사실, `공격자 가정`은 별도 탭의 초기 자원, `계산`은 시나리오를 합쳐 산출하는 접촉 기회다. `선행 결과`는 `static.P`의 초기 fact가 아니며, `미해결`은 DFD·시나리오만으로 참이라고 말할 수 없는 조건이다. 원본 스텐실 이름과 속성은 [고정 판본 `SPACE.tb7`](https://github.com/Hanjan-inSANE/MS-TMT-Space-Template/blob/c678dbfc34b14b46a0ca706a576df2fa0da6f36a/SPACE.tb7)의 [작업공간 사본](../workspace_data/references/MS-TMT-Space-Template/SPACE.tb7)과 대조했다.

[AutoTARA 논문](https://www.usenix.org/system/files/vehiclesec26-park.pdf)은 시스템 자산·인터페이스를 모델링하고 분석자가 Entry와 Target을 고른 뒤 경로를 생성한다. 논문의 Tesla 사례에 등장하는 구체적 취약점은 **알려진 사건의 사례 정보**다. 새 임무의 설계자에게 같은 깊이의 제품·버전·CVE를 요구할 근거로 사용하지 않는다. SPARTA는 [지상 시스템](https://sparta.aerospace.org/technique/IA-0007/), [외부 RF 주체](https://sparta.aerospace.org/technique/IA-0008/), [협력기관·공급자·사용자 연결](https://sparta.aerospace.org/technique/IA-0009/), [ATLO](https://sparta.aerospace.org/technique/IA-0012/) 같은 **진입면 종류**를 제시하지만, 특정 임무의 실제 접근 가능한 요소를 자동으로 알려주지는 않는다.

### 모든 경로에 공통인 시나리오 선택

| 공격 흐름 시작 말단 사실 | 대상 요소 | GitHub의 어떤 요소와 매핑되는가 | 필요한 property 또는 출처 |
| --- | --- | --- | --- |
| 공격을 시작할 **외부 입력면**을 Entry로 선택한다. | DFD에 그린 `ground access terminal`, 사용자 입력을 받는 `ground service`, 위성 `comms`의 수신 인터페이스, ATLO 시험 접점 등 중 **실제 한 요소/흐름** | 선택한 요소에 따라 `Ground Segment Access Terminal Module Process`, `Ground Segment Command Module Process`, `Space Segment Communication Module Process`, `User IO`, `Uplink or Downlink Communication` 등 | **시나리오:** Entry의 DFD ID. **DFD:** 그 요소가 정상 시스템의 어떤 입력 흐름에 연결되는지. 선택 자체가 침해 성공은 아니다. 별도 `공격자가 이미 접근 가능` 체크를 모든 요소에 붙이지 않는다. |
| 공격 대상과 최종 IMP 목표를 선택한다. | DFD의 `payload`, `C&DH`, `DB`, 위성 등 실제 목표 | 실제로 선택한 원본 프로세스·저장소 스텐실. 위성 그룹과 IMP에는 별도 원본 스텐실 없음 | **시나리오:** 대상 DFD ID, IMP ID. IMP 선택은 이미 달성된 결과가 아니다. |
| 분석 창·위성별 시작 모드와 공격자의 **초기** 자원을 고른다. | 대상 위성 그룹, 시간 창, 공격자 가정 탭 | 위성 그룹·공격자 자원은 MS-TMT의 공격자 스텐실로 매핑하지 않음 | **시나리오:** 위성별 `pre_launch/operational/safe`, 분석 시점·위치, 초기 장비·도구·서비스 이용권·초기 자격. TECH로 나중에 얻을 자료·키·권한은 초기값이 아니다. |

## 18개 시작 TECH별 말단

### REC-0001.01 · 소프트웨어 설계 정보 조사

공개 자료와 비공개 자료는 **OR**다. 비공개 자료의 실제 사본을 얻는 과정은 별도 선행 TECH 결과로 거슬러 올라간다. [REC-0001](https://sparta.aerospace.org/technique/REC-0001/)은 공개 논문·특허·발표자료 등도 정보 출처로 든다.

| 공격 흐름 시작 말단 사실 | 대상 요소 | GitHub의 어떤 요소와 매핑되는가 | 필요한 property 또는 출처 |
| --- | --- | --- | --- |
| 공개 경로: 대상 임무의 설계·구성 정보가 공개 자료로 제공된다. | 공개 자료 항목. 반드시 시스템 DFD의 `DB`일 필요는 없음 | 공개 웹 문서 전용 원본 스텐실 없음. 임무 시스템 안의 저장소를 그릴 때만 `File System`/`Database` | **시나리오/자료 목록:** 공개 여부와 자료 종류=`설계·구성 정보`, 대상 임무. 이를 조사해 이해한 상태는 REC 결과다. |
| 비공개 경로: 대상 설계 자료가 협력기관·공급자의 저장소에 있다. | 해당 기관의 `DB` 또는 `File System` | `Database`, `File System`, `Generic Space System Data Store` | **DFD:** 저장 데이터 종류=`설계·구성 자료`, 소속 기관·임무. 저장 사실만으로 공격자의 열람·사본 확보를 만들지 않는다. |
| 비공개 경로: 공격자가 그 자료의 내용을 실제 확보한다. | 위 `DB`의 설계 자료 항목 | 자료 저장소는 `Database`/`File System`; **공격자 확보 상태에 대응하는 스텐실은 없음** | **선행 결과:** 협력기관/공급자 접근, 자료 열람·유출 TECH의 **해당 자료 사본 확보 결과**가 필요하다. 현재 그래프의 일괄 `R01+R13`과 역할별 read 입력을 그대로 쓰지 않는다. 자료에 도달했다는 이유만으로 확보를 도출할 수 없으면 이 가지는 미해결로 남긴다. |

### REC-0008.03 · 알려진 취약점 조사

| 공격 흐름 시작 말단 사실 | 대상 요소 | GitHub의 어떤 요소와 매핑되는가 | 필요한 property 또는 출처 |
| --- | --- | --- | --- |
| 공격자가 공개 취약점 자료를 조사한다. | 시스템 DFD 바깥의 공개 취약점 자료; 조사 대상은 DFD의 실제 `OS Process/C&DH/payload` 중 선택한 요소 | 공개 취약점 DB 전용 MS-TMT 스텐실 없음; 대상 요소는 각각 `OS Process`, `Space Segment Command and Data Handling Module Process`, `Space Segment Scientific Payload Module Process` | **기본 UI property 없음.** 공개 자료 검색은 REC의 행위다. 제품·버전을 입력하지 않으면 결과는 `관련 약점 후보를 조사함`까지다. 특정 위성 요소에 **적용되는 결함을 찾았다**는 결과는 공개된 구성 식별 정보 또는 선행 TECH에서 얻은 구성 자료와 실제로 일치할 때만 별도 분기로 낸다. [REC-0008.03](https://sparta.aerospace.org/technique/REC-0008/03/) |

### RD-0003.01 · exploit 또는 payload 준비

| 공격 흐름 시작 말단 사실 | 대상 요소 | GitHub의 어떤 요소와 매핑되는가 | 필요한 property 또는 출처 |
| --- | --- | --- | --- |
| 대안 A: 공격자가 도구를 새로 **확보·조정할 출처와 역량**을 갖고 있다. | 공격자 가정 탭의 `도구 획득 경로·제작 역량` | 공격자 도구/조달 경로의 원본 스텐실 없음 | **공격자 가정:** 출처=`공개 도구/코드`, `구매·중개`, `자체 개발·조정` 중 해당 경로와 필요한 역량. `RD-0003.01`을 수행한 뒤 도구 보유 결과를 만든다. 정확한 표적 CVE는 기본 전제가 아니다. [RD-0003.01](https://sparta.aerospace.org/technique/RD-0003/01/) |
| 대안 B: 공급자·연구자의 **비공개 도구를 훔치는** 경로를 쓴다. | 공급자/연구자 `DB` 또는 코드 저장소 | 실제 저장소가 DFD에 포함되면 `File System`/`Database` | **DFD:** 알려진 경우에만 저장 데이터 종류=`exploit/연구 코드`. **선행 결과:** 해당 저장소 접근과 코드의 실제 확보. 저장소가 있다는 사실만으로 탈취를 완료하지 않는다. |
| 대안 C: 공격자가 특정 exploit를 **처음부터 보유**한다. | 공격자 가정 탭의 `초기 exploit/payload` | 대응 스텐실 없음 | **공격자 가정:** 도구 종류와 적용 대상 범위. 이 대안은 새 획득 결과가 아니므로 `RD-0003.01`을 건너뛴다. 실제 목표에 통하는지는 이후 공격 단계에서 검증한다. |

### IA-0012 · 조립·시험·발사 환경 침해

| 공격 흐름 시작 말단 사실 | 대상 요소 | GitHub의 어떤 요소와 매핑되는가 | 필요한 property 또는 출처 |
| --- | --- | --- | --- |
| 임무가 ATLO/시험 단계이며 시험 접점이 실제 구성도에 있다. | `test controller`, `EGSE/시험 OS`, `Boot Loader`, 시험용 `bus`/`User IO` | `OS Process`, `Boot Loader`, `Intra Segment Link`, `User IO`; ATLO/EGSE 전용 원본 스텐실 없음 | **DFD:** 시험 요소·흐름·소속. **시나리오:** 해당 위성의 `pre_launch` 시점. 존재하지 않는 시험 접점을 자동 생성하지 않는다. |
| 분석자가 시험 환경의 외부 입력면을 Entry로 **표시**한다. | 위 `test controller/접속점` | 실제로 고른 `OS Process`/`User IO` | **시나리오 선택만 필요:** DFD 요소/흐름 ID에 Entry 표시. 스텐실의 새 property는 필요 없다. 이전 문서의 `미해결`은 Entry 표시가 아니라, 그 뒤의 **실행·저장소 변경 성공**을 어떤 TECH 결과로 낼지에 관한 문제다. |

### IA-0009.03 · 사용자 세그먼트에서 임무 경로로 진입

| 공격 흐름 시작 말단 사실 | 대상 요소 | GitHub의 어떤 요소와 매핑되는가 | 필요한 property 또는 출처 |
| --- | --- | --- | --- |
| 정상 사용자 요청이 **하나 이상의 중간 요소를 거쳐** 임무 서비스로 이어진다. | `user terminal`, 중간 `gateway/queue/processor`, 최종 `ground service`, 이들을 잇는 각 데이터 흐름 | `User Segment Transmission and Reception Module Process`, 중간 요소의 실제 `OS Process`/`Ground Segment Access Terminal Module Process`, 각 구간의 `Ground to Ground Communication` 또는 `User IO` | **DFD:** 방향 있는 **경로 전체**의 끝점·흐름 유형·전달 데이터 종류(예: 사용자 요청/탑재체 tasking). 직접 연결을 요구하지 않는다. 중간 요소가 관리 명령으로 변환한다는 사실은 별도 기능/TECH 근거가 필요하다. |
| 사용자 쪽 입력면을 Entry로 고른다. | 위 `user terminal` 또는 사용자 요청 수신 서비스 | 실제 사용자/지상 프로세스 스텐실 | **시나리오:** Entry ID·공격자 초기 접근 형태. 사용자 도메인 침해와 임무 핵심으로의 이동은 IA-0009.03 및 후속 TECH의 결과로 추적한다. |

### RD-0005.01 · 발사 서비스 또는 궤도 자산 확보

| 공격 흐름 시작 말단 사실 | 대상 요소 | GitHub의 어떤 요소와 매핑되는가 | 필요한 property 또는 출처 |
| --- | --- | --- | --- |
| 공격자가 발사·배치 서비스를 이용할 수 있다. | 공격자 가정 탭의 `발사 서비스 이용권` | 계약/이용권 전용 원본 스텐실 없음 | **공격자 가정:** 서비스 유형·이용 범위. 서비스 이용으로 궤도 자산을 실제 배치한 상태는 별도 결과다. |
| 공격자가 궤도 자산을 이미 소유한다는 대안도 있다. | 공격자 가정 탭의 `초기 궤도 자산` | 공격자 자산을 DFD에 그리지 않음 | **공격자 가정:** 자산 종류·초기 통제. 이 사실은 `RD-0005.01 Launch Services`를 수행한 결과가 아니다. 기존 그래프의 `A09 → RD-0005.01` 연결을 제거하고, 소유 자산을 이용하는 후속 경로의 초기 사실로 직접 둔다. |

### RD-0005.02 · 비운동 물리 ASAT 자산

| 공격 흐름 시작 말단 사실 | 대상 요소 | GitHub의 어떤 요소와 매핑되는가 | 필요한 property 또는 출처 |
| --- | --- | --- | --- |
| 공격자가 레이저/HPM 자산을 보유한다. | 공격자 가정 탭의 `레이저/HPM` | 공격자 자산 전용 원본 스텐실 없음 | **공격자 가정:** 자산 종류·위치/배치. |
| 해당 시점에 그 자산과 목표의 물리적 조사 기회가 있다. | 목표 위성의 실제 `optical payload/전자장치`, 공격자 물리 자산 | 목표가 광학 탑재체라면 `Space Segment Scientific Payload Module Process`; 전자장치는 실제 표적 프로세스. **레이저 조사 자체는 통신 데이터 흐름 스텐실이 아님** | **계산:** 시간·위치/궤도·거리·시선·지향. `uplink/downlink/crosslink`의 통신 도달과 분리한다. 현재 시나리오 계산기가 물리 조사 기회를 계산하지 못하면 이 경로는 미검증이다. [RD-0005.02](https://sparta.aerospace.org/technique/RD-0005/02/) |

### IA-0009.01 · 협력기관 연결을 통한 진입

| 공격 흐름 시작 말단 사실 | 대상 요소 | GitHub의 어떤 요소와 매핑되는가 | 필요한 property 또는 출처 |
| --- | --- | --- | --- |
| 협력기관에서 임무로 자료·요청을 보내는 **정상 경로**가 있다. | 협력기관 `ground service/DB` → 임무 `ground service/DB` | `Ground Segment Access Terminal Module Process`, `Database`/`File System`, `Ground to Ground Communication` | **DFD:** 양쪽 요소, 흐름 방향·데이터 종류=`파일/절차/탑재체 tasking/TT&C 피드` 중 실제 내용, 기관·임무 관계. 모든 협력기관에 TT&C 피드를 가정하지 않는다. |
| 협력기관 쪽 입력면을 Entry로 선택하거나 선행 TECH로 그쪽 접근을 얻는다. | 협력기관 `access terminal/portal` | `Ground Segment Access Terminal Module Process` 또는 실제 지상 프로세스 | **시나리오 또는 선행 결과:** Entry 선택은 접촉 출발점이다. 협력기관 도메인 침해, 자료 열람, 임무 측 승인 경로 통과는 각각 별도 결과다. |

### RD-0002.01 · 임무 운영 지상 시스템 확보

| 공격 흐름 시작 말단 사실 | 대상 요소 | GitHub의 어떤 요소와 매핑되는가 | 필요한 property 또는 출처 |
| --- | --- | --- | --- |
| Entry에서 임무 지상 시스템으로 **중간 요소를 거치는 정상 경로**가 있다. `ground command`가 외부에 직접 붙어 있을 필요는 없다. | 외부 입력을 받는 `access terminal`, 중간 `gateway/OS Process`, 목표 `ground command` | `Ground Segment Access Terminal Module Process`, 중간 `OS Process`, `Ground Segment Command Module Process`, 각 구간의 `Ground to Ground Communication`/`User IO` | **DFD:** 실제로 그린 방향 있는 경로와 임무 소속. 어느 요소가 외부 입력을 처음 받는지만 Entry로 고른다. `ground command`는 내부에 있어도 된다. 별도 제품·버전·CVE 입력을 요구하지 않는다. |
| 해당 입력면을 Entry로 고르고 공격자 초기 자원을 정한다. | 위 `ground access terminal/command` | 선택된 원본 지상 프로세스 | **시나리오:** Entry ID, 도구·초기 자격이 있다면 그 범위. SPARTA는 피싱·원격지원·기업망 피벗·서비스 악용 등 다양한 접근을 설명한다. **어떤 방법이 해당 임무에서 성공하는지는** 선행 TECH/결과 경로로 보여야 한다. [RD-0002.01](https://sparta.aerospace.org/technique/RD-0002/01/) |

### RD-0002.02 · 제3자 지상 서비스 확보

| 공격 흐름 시작 말단 사실 | 대상 요소 | GitHub의 어떤 요소와 매핑되는가 | 필요한 property 또는 출처 |
| --- | --- | --- | --- |
| 임무와 연결된 제3자 지상 서비스가 있다. | 제공자의 `ground access terminal/ground comms`, 임무로 가는 흐름 | `Ground Segment Access Terminal Module Process`, `Ground Segment Transmission and Reception Module Process`, `Ground to Ground Communication` 또는 실제 RF 흐름 | **DFD:** 서비스 운영 주체·임무 관계, 흐름의 양 끝·종류. 제3자 서비스 존재만으로 주/예비 임무 지상국이 아니다. |
| 제공자 입력면을 Entry로 고르거나 초기 서비스 이용권을 가정한다. | 제공자 `portal/API`, 공격자 가정 탭의 이용권 | 포털은 `Ground Segment Access Terminal Module Process`; 이용권 스텐실 없음 | **시나리오:** 선택한 Entry 또는 공격자 서비스 이용 범위. 제공자 침해·다른 고객 자료 접근·명령 권한은 후속 결과로 분리한다. |

### RD-0001.02 · 상업 지상국 서비스 이용

여기서 서비스 이용은 **지상국 전체를 구매했다는 뜻이 아니다.** [RD-0001.02](https://sparta.aerospace.org/technique/RD-0001/02/)는 상업 지상국 네트워크/GSaaS에서 **안테나 운용 시간·RF 송수신·일정 서비스**를 빌리는 경우와, **탈취한 고객 계정**으로 이용하는 경우를 구분해 설명한다. 자체 장비 구입은 `RD-0001.01`, 제공자 시스템 침해는 `RD-0002.02` 쪽이다. 이용권이나 탈취 계정은 DFD 스텐실이 아니다.

| 공격 흐름 시작 말단 사실 | 대상 요소 | GitHub의 어떤 요소와 매핑되는가 | 필요한 property 또는 출처 |
| --- | --- | --- | --- |
| 대안 A: 공격자가 **계약·대여**로 특정 지상국 서비스 시간을 사용할 수 있다. | 공격자 가정 탭의 `상업 지상국 서비스` | 이용권 전용 원본 스텐실 없음; 서비스 시설을 임무 DFD에 모델링한다면 `Ground Segment Transmission and Reception Module Process` | **공격자 가정:** 제공자/서비스 ID, 일정 요청·수신·송신 중 허용 범위. 이미 확보된 이용권이라면 획득 RD 단계를 중복하지 않는다. |
| 대안 B: 제공자의 **고객 계정**을 탈취해 서비스를 쓴다. | 서비스 포털과 공격자가 얻은 계정 | 포털은 `Ground Segment Access Terminal Module Process`; 공격자 계정 보유는 스텐실 없음 | **선행 TECH 결과:** 계정 탈취/제공자 접근으로 얻은 실제 서비스 이용 범위. `RD-0002.02` 제공자 시스템 침해와도 구분한다. |
| 해당 지상국 시설과 목표 위성의 **정상 RF 경로가 설계에 포함된 경우**, 분석 시점에 접촉 창이 성립한다. | `ground comms` ↔ 위성 `comms`의 `uplink/downlink` 흐름 | `Ground Segment Transmission and Reception Module Process`, `Space Segment Communication Module Process`, `Uplink or Downlink Communication` | **DFD:** 정상 상향·하향 흐름의 양 끝과 방향. **계산:** 위치·궤도·시간·지향·장비로 접촉 기회를 확인한다. 지상국이 임무의 `주/예비`일 필요는 없고, 접촉이 승인된 명령 권한을 뜻하지도 않는다. |

제공자의 시설이 **정상 임무 DFD에 없는 외부 송신원**이라면 정상 `uplink/downlink` 선을 꾸며 넣지 않는다. 공격자 가정의 서비스 시설과 DFD의 목표 위성 `comms` 수신면을 시나리오에서 연결해 **RF 송신 시도 기회**를 계산한다.

### IA-0009.02 · 공급자 경로를 통한 진입

| 공격 흐름 시작 말단 사실 | 대상 요소 | GitHub의 어떤 요소와 매핑되는가 | 필요한 property 또는 출처 |
| --- | --- | --- | --- |
| 공급자 개발·배포·지원 시스템에서 임무로 향하는 정상 경로가 있다. | `vendor build/portal/DB` → 임무 `ground command/update endpoint` | 공급자 쪽 `OS Process`, `File System`/`Database`, 지상 쪽 `Ground Segment Command Module Process`/`Ground Segment Access Terminal Module Process`, `Ground to Ground Communication` | **DFD:** 공급자·임무 소속, 흐름 양 끝·데이터 종류=`소프트웨어/설정/지원 요청` 중 실제 내용. |
| 공급자 쪽 입력면을 Entry로 고르거나 선행 TECH로 공급자 접근을 얻는다. | 공급자 `portal/OS Process` | `Ground Segment Access Terminal Module Process`/`OS Process` 중 실제 요소 | **시나리오 또는 선행 결과:** Entry 선택만으로 빌드 산출물 수정·임무 시스템 침해가 되지 않는다. 설계자가 공급자의 CVE나 계정 목록을 입력하지 않는다. [IA-0009.02](https://sparta.aerospace.org/technique/IA-0009/02/) |

### RD-0001.01 · 지상 RF 장비 획득

| 공격 흐름 시작 말단 사실 | 대상 요소 | GitHub의 어떤 요소와 매핑되는가 | 필요한 property 또는 출처 |
| --- | --- | --- | --- |
| 공격자가 Rx 또는 Tx 장비를 처음부터 갖고 있다. | 공격자 가정 탭의 `RF 장비` | 공격자 장비를 시스템 DFD에 놓지 않음. 원본 `User Segment Transmission and Reception Module Process`는 **정상 사용자 세그먼트 요소**에만 사용 | **공격자 가정:** `수신기/송신기` 종류·배치·필요한 RF 범위. 이 경우 장비 획득 RD 단계는 생략하고 후속 관측·송신 TECH의 초기 자원으로 쓴다. |
| 장비를 이 공격 도중 획득하는 경로라면 시작 자원으로 넣지 않는다. | 아직 없는 공격자 RF 장비 | 대응 스텐실 없음 | **선행 결과/경로 수정:** 실제 조달·임대·탈취 경로의 결과로 장비 보유를 만든다. “처음부터 있음 → 획득 TECH” 중복을 제거한다. [RD-0001.01](https://sparta.aerospace.org/technique/RD-0001/01/) |

### RD-0002.03 · 제3자 위성/호스티드 탑재체

**정상 교차링크를 쓰는 경로:** DFD에 두 위성 사이의 `Crosslink Communication`을 먼저 그린다. 시나리오 계산은 그 선을 새로 만드는 게 아니라, **그 선이 분석 시점에 사용 가능한 접촉인지** 판단한다. `uplink/downlink`도 같은 두 층을 가진다. **공격자 소유 위성의 미승인 송신:** 공격자 위성을 정상 DFD에 그리거나 정상 crosslink를 자동 생성하지 않는다. 시나리오가 대상 수신 인터페이스와 물리적 접촉·형식 호환을 확인해 **공격 시도 가능성**을 만들고, 신뢰·수락은 후속 조건으로 둔다.

| 공격 흐름 시작 말단 사실 | 대상 요소 | GitHub의 어떤 요소와 매핑되는가 | 필요한 property 또는 출처 |
| --- | --- | --- | --- |
| 정상 운용에서 두 위성 사이에 교차링크를 사용한다. | 두 위성 `comms`와 그 사이 `crosslink` 화살표 | 양쪽 `Space Segment Communication Module Process`, `Crosslink Communication` | **DFD:** 정상 교차링크의 양 끝·방향·운반 데이터. 시나리오가 물리 접촉을 계산해도 이 설계 흐름 자체를 새로 추가하지 않는다. |
| 분석 시점에 **그 정상 교차링크**가 실제로 사용 가능한가. | 위 두 위성과 같은 `crosslink` ID | `Crosslink Communication`; 위성 그룹에는 원본 스텐실 없음 | **계산:** 두 궤도·시점·시선·장비/형식 조건. `설계에 선 있음 AND 이 시점에 접촉 가능`이면 정상 링크 기회가 성립한다. 선 존재와 창별 도달은 각각 다른 입력/결과다. |
| 다른 운영자의 위성/탑재체를 **처음부터 통제한다고 명시적으로 가정**하거나, 그 통제권을 얻는 선행 TECH가 있다. | 시나리오의 `상대 위성/호스티드 탑재체` 참조 또는 선행 TECH 결과 | 정상 시스템 DFD에는 실제 상대 위성의 `Space Segment Communication Module Process`/`Space Segment Scientific Payload Module Process`만 표시; 공격자는 DFD에 없음 | **공격자 가정 OR 선행 결과:** **같은 상대 자산 ID**의 통제. 공격자가 **자기 위성**을 소유한 경우는 제3자 위성 침해 `RD-0002.03`이 아니라 [IA-0008.02 Rogue Spacecraft](https://sparta.aerospace.org/technique/IA-0008/02/) 등 별도 경로다. 이전 그래프의 `지상 서비스 침해 R01 → 제3자 위성 통제`는 중간 권한 경로가 없어 미해결이다. |

### RD-0005.04 · 전자적 ASAT 자산

| 공격 흐름 시작 말단 사실 | 대상 요소 | GitHub의 어떤 요소와 매핑되는가 | 필요한 property 또는 출처 |
| --- | --- | --- | --- |
| 공격자가 재머 **또는** 신호 스푸퍼 자산을 갖고 있다. | 공격자 가정 탭의 `재머/스푸퍼` 장비 | 공격자 장비의 원본 스텐실 없음 | **공격자 가정:** 장비 종류=`재머/스푸퍼`와 대상 신호 범위. 장비 종류를 고른 뒤 동일 자산에 별도 `재밍 능력 있음/스푸핑 능력 있음` 체크를 반복하지 않는다. 실제 교란은 후속 EX 결과다. [RD-0005.04](https://sparta.aerospace.org/technique/RD-0005/04/) |

### EX-0005.01 · 설계 결함 이용

| 공격 흐름 시작 말단 사실 | 대상 요소 | GitHub의 어떤 요소와 매핑되는가 | 필요한 property 또는 출처 |
| --- | --- | --- | --- |
| 설계자가 **실제로 아는** 시험·디버그·제어 인터페이스가 있으면 해당 시스템 요소에 표시한다. | 실제 `Boot Loader/OS Process/C&DH/payload`와 그 접점 | `Boot Loader`, `OS Process`, `Space Segment Command and Data Handling Module Process`, `Space Segment Scientific Payload Module Process`, 실제 `User IO`/`Intra Segment Link` | **선택적 DFD:** 존재하는 인터페이스 종류·대상. 인터페이스의 존재는 설계 결함이나 공격 성공의 증거가 아니다. |
| 특정 설계 결함이 알려져 있지 않다면 `EX-0005.01`의 성공 경로를 자동으로 생성하지 않는다. | 결함을 주장한 대상 하드웨어/기능 | 실제 대상 프로세스; 결함 전용 원본 스텐실 없음 | **표시 방식:** 설계 정보 조사나 시험 TECH의 결과로 **해당 요소의 구체적 결함 단서**가 나왔거나, 사용자가 검증된 설계 errata를 선택한 경우에만 그 사례의 EX 분기를 연다. 근거가 없으면 분석 화면에 `추가 정보가 필요한 후보`로만 표시하고 IMP 성공 경로에는 포함하지 않는다. `알 수 없는 결함이 있음` 체크박스를 만들지 않는다. 테스트 모드·타이머·DMA 등은 원문의 **OR 사례**이므로 일괄 AND 조건을 폐기한다. [EX-0005.01](https://sparta.aerospace.org/technique/EX-0005/01/) |

### EX-0014.05 · 탄도미사일 서명 위장

이 TECH의 기만 자산은 임의의 위성이나 일반 payload가 아니라 **탄도미사일 표적처럼 보이게 하는 기만체 또는 신호원**이다. 대상도 조기경보·미사일방어 감지/추적 체계여야 한다. [EX-0014.05](https://sparta.aerospace.org/technique/EX-0014/05/)

| 공격 흐름 시작 말단 사실 | 대상 요소 | GitHub의 어떤 요소와 매핑되는가 | 필요한 property 또는 출처 |
| --- | --- | --- | --- |
| 임무에 조기경보 센서와 그 탐지·추적 처리 경로가 있다. | 위성 `early-warning sensor/payload`, 지상 `payload processor/mission analysis` | 센서에는 `Space Segment Scientific Payload Module Process`; 지상 센서 자료 처리에는 **원본 표기 그대로** `Ground Segment Payload Process Module Proces`, 판단·운용 분석에는 `Ground Segment Mission Analysis Module Process`. `Ground Segment Tracking and Ranging Module Process`는 원본상 **위성 궤도 추적** 기능이므로 탄도미사일 추적기로 자동 대응하지 않는다 | **DFD:** 위성 payload의 기능=`조기경보/미사일 탐지`, 지상 처리의 기능/입력 자료. 위성→지상 센서 자료를 실제로 보내는 경우에는 그 `Uplink or Downlink Communication` 하향 흐름을 표시한다. 센서 내부의 임의 데이터 흐름을 추가로 강제하지 않는다. 이 임무 기능이 없으면 이 TECH는 제외한다. |
| 공격자가 서명 위장용 기만체 또는 신호원을 준비한다. | 공격자 가정 탭의 `탄도미사일 기만체/신호원` | 공격자 자산 스텐실 없음 | **공격자 가정:** 자산 종류·배치. 일반 근접 위성과 같은 것으로 묶지 않는다. |
| 기만체/신호원이 **탄도미사일처럼 보이는 레이더·열 신호**를 만들고 해당 시점에 조기경보 센서의 관측 범위에 들어온다. | 위 조기경보 `payload`와 공격자 기만체/신호원 | 목표 센서는 `Space Segment Scientific Payload Module Process`; 공격자 기만체는 시스템 DFD 밖 | **공격자 가정:** 기만체의 표적 서명 유형. **계산:** 기만체 위치·궤적·시간과 센서 시야의 중첩. 이것이 문서의 `기만 장면` 뜻이다. 센서가 실제로 거짓 표적을 믿고 방어 자원을 쓰는 일은 EX/IMP 결과이지 시작 설정이 아니다. |

### RD-0005.03 · 운동에너지 물리 ASAT 자산

| 공격 흐름 시작 말단 사실 | 대상 요소 | GitHub의 어떤 요소와 매핑되는가 | 필요한 property 또는 출처 |
| --- | --- | --- | --- |
| 공격자가 직접상승 또는 공궤도 운동에너지 자산을 처음부터 보유·통제한다. | 공격자 가정 탭의 **동일 자산 ID** | 공격자 자산 원본 스텐실 없음 | **공격자 가정:** 자산 종류·초기 통제. 별도 `R10`으로 같은 자산의 통제권을 다시 증명하게 하지 않는다. 처음부터 보유했다면 획득 TECH의 중복 여부를 검토한다. |
| 특정 시점에 그 자산이 목표에 물리적으로 접근할 기회가 있다. | 목표 위성 또는 지상 시설, 공격자 운동에너지 자산 | 표적에 따라 `Space Segment Scientific Payload Module Process`, `Space Segment Communication Module Process`, `Ground Segment Transmission and Reception Module Process` 등 **실제로 선택된 요소**. 물리 충돌은 `Uplink or Downlink Communication`/`Crosslink Communication` 데이터 흐름이 아님 | **계산:** 궤도·위치·시점·접근 기하. 현재 시나리오 계산기가 지원하지 않으면 성립을 주장하지 않는다. 명중·피해는 RD의 보유 사실과도 다른 후속 결과다. [RD-0005.03](https://sparta.aerospace.org/technique/RD-0005/03/) |

## 기존 그래프에서 제거·분리할 조건

| 기존 시작 조건 | 처리 | 이유 |
| --- | --- | --- |
| 모든 지상 침해 앞의 `R01 = 네트워크 허용 AND 알려진 취약점+exploit OR 초기 자격` | **일괄 필수조건 제거.** 설계 DFD의 Entry와 정상 입력 흐름, 공격자 가정, SPARTA의 구체적 접근 경로로 다시 연결 | 설계자는 대상의 비공개 CVE·계정·포트를 모를 수 있다. DFD 화살표는 그 서비스의 접근 성공도 뜻하지 않는다. 성공 증거가 없으면 후보 경로로 표시한다. |
| 비공개 자료의 `R13 = 침해 AND 역할별 DB read` | **일괄 역할 목록 제거.** DB의 실제 자료 종류·소속만 설계 입력으로 둔다 | 어떤 역할이 모든 자료를 읽는지 설계 전에 알 수 없고, 한 시스템 침해로 모든 DB 내용을 얻을 수도 없다. 자료 사본 확보는 선행 EXF/REC 결과와 같은 자료 ID로 연결한다. |
| 모든 대상 요소의 `S08 = 제품·버전과 적용 취약점` | **기본 property에서 제외.** 알려진 식별 정보가 있을 때의 선택적 분석 분기로 남김 | 맞춤형 위성·비공개 구현에 대해 설계자가 제품/버전/결함을 확정할 수 없다. |
| `S26 = 시험·디버그 인터페이스 있음`을 `EX-0005.01` 전반에 필수화 | **사례 한정으로 축소** | 원문에는 여러 독립적인 설계 결함 사례가 있다. 포트가 없는 결함도 있고 포트가 있어도 결함은 아닐 수 있다. |
| 공격자 RF/교란/궤도/물리 장비를 DFD 요소로 배치 | **공격자 가정으로 이동** | 시스템 DFD는 설계자가 모델링하는 정상 시스템이다. 공격자와의 접촉은 별도 시나리오로 계산한다. |
| `A09(초기 소유 궤도 자산) → RD-0005.01(발사 서비스 획득)` 및 `자기 위성 → RD-0002.03(제3자 위성 침해)` | **기법 의미와 맞지 않는 연결 제거** | 이미 소유한 위성은 발사 서비스를 이용해 새로 획득한 결과도, 다른 운영자의 위성을 침해한 결과도 아니다. |
| DFD 교차링크 선 = 현재 교신 가능, RF 통신 접촉 = 물리 충돌/레이저 조사 가능 | **설계상 흐름과 시점별 계산을 분리** | 통신 링크의 존재와 활성 창은 다르며, 비통신 물리 공격을 데이터 흐름으로 꾸밀 수 없다. |

## 표와 공격 그래프의 현재 상태

이 표는 **시작 말단의 출처를 분류하는 검토표**다. 스텐실과 property를 최종 확정한 표도 아니고, 기존 1,250개 경로가 모두 현재 조건으로 유효하다는 검증 결과도 아니다. 기존 엑셀·그래프 생성 코드에는 아래 조건이 여전히 남아 있어 **공격 그래프를 다시 계산해야 한다**.

| 기존 시작 절/연결 | 그래프에서 고칠 내용 |
| --- | --- |
| `REC-0008.03: S08;S07(publicReadable)` | 공개 취약점 **조사 결과**와 특정 대상에 **적용됨**을 구분. 대상 정보가 없으면 적용 결함 사실을 자동 생산하지 않는다. |
| `RD-0003.01: A06;S08` | 초기 도구 보유는 RD 생략. RD를 수행한다면 공개·구매·자체 조정·탈취 **획득 경로별 OR** 결과로 도구 보유를 만든다. 대상의 알려진 결함을 일괄 시작 조건으로 쓰지 않는다. |
| `IA-0012`, `IA-0009.03`, `RD-0002.01` 등의 직접 접속 표현 | Entry 표시 자체는 시나리오 선택. 정상 DFD의 **다중 구간 방향 경로**를 허용하고 침해/실행 결과는 별도 TECH에 둔다. |
| `RD-0001.02: A10;S14` | `주/예비 지상국`을 상업 서비스 이용의 필수 조건에서 제거. 계약·대여와 탈취 계정은 OR 분리; RF 상향/하향 경로는 설계 흐름과 시점별 접촉을 결합한다. |
| `RD-0002.03: A01;S19;C02;R01 OR A09;R10` | 정상 교차링크·접촉·상대 위성 통제를 분리. 제3자 위성 통제권의 생산자가 없으면 해당 경로를 닫힌 경로로 세지 않는다. 자기 위성 소유를 제3자 위성 침해로 연결하지 않는다. |
| `EX-0005.01: S08;S26;R06` | 원문의 **서로 다른 설계 결함 사례**를 일괄 AND로 묶지 않는다. 해당 결함의 검증된 근거가 없으면 IMP 성공 경로에서 제외하고 추가 정보가 필요한 후보로 표시한다. |
| `EX-0014.05: A09;S21;C05` | 일반 근접 위성/일반 payload를 기만체/조기경보 센서로 자동 치환하지 않는다. 탄도미사일 서명·조기경보 기능·관측 기하가 맞는 임무에만 적용한다. |
| 비통신 물리 공격에 RF `linkCapable`을 재사용하는 절 | 레이저/HPM·운동에너지 접근은 별도 물리 기회 계산이 있어야 한다. 계산 지원이 없으면 해당 경로를 검증된 공격 경로로 표시하지 않는다. |

## 다음 검증에서 유지할 구분

- `static.P`에는 설계자가 고른 DFD 사실, 시나리오의 **초기** 공격자 가정·Entry·목표·시점, 그리고 지원되는 계산기가 산출한 접촉 사실만 넣는다. 접근 성공, 비공개 자료 사본, 유효 명령 수락, 결함 촉발은 TECH 결과다.
- SPARTA는 **진입면 후보의 유형**을 알려준다. 실제 Entry 후보는 사용자가 그린 정상 흐름에서 외부 입력과 만나는 요소를 찾아 제안하고, 분석자가 선택한다. 외부 송신 가능 여부·가시성·대역 등은 별도 시나리오 계산으로 확인한다.
- `RD-0002.03`의 지상 서비스 침해 → 제3자 위성 제어, `EX-0005.01`의 알려지지 않은 설계 결함 성공, 물리 자산의 접촉·효과는 현재 그래프에서 **static 입력만으로 닫히지 않는다**. 원문에 근거한 선행 TECH 또는 시나리오 계산이 없으면 공격 성공 경로로 확정하지 않는다.
