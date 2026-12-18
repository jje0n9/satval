export interface Vertex {
  id: number;
  kind: string;
  label: string;
  predicate?: string;
  arguments?: string[];
  rule_number?: number;
  sparta_id?: string;
  technique_name?: string;
  route_nodes?: string[];
  route_flows?: string[];
  flow_ends?: string[];
  sources?: string[];
  entry_id?: string;
  frame_flow?: string;
}

export interface Scope {
  entryId: string;
  entryName: string;
  targetName: string;
  targetId: string;
  goalTitle: string;
  frameFlow?: string;
  names: Record<string, string>;
  values: Record<string, string>;
}

const helperNames: Record<string, string> = {
  "Associate Service Login With Mission": "로그인한 지상 서비스와 담당 위성 임무 연결",
  "Check Ground Login And Session Scope": "같은 자격으로 로그인하는 진입 요소와 허용된 관리망 확인",
  "Check Legacy VPN Login And Session Scope": "기존 입력에서 로그인 자격과 허용된 관리망 확인",
  "Initial Resource Control": "가정한 자원을 처음부터 보유하는지 확인",
  "Reach Ground Service": "시작 요소에서 지상 서비스까지 연결되는지 확인",
  "Log In At Entry": "시작 요소에서 보유한 자격으로 로그인",
  "Log In At Reachable Ground Service": "도달 가능한 지상 서비스에서 로그인",
  "Log In After Ground Session Move": "이동한 지상 서비스에서 다시 로그인",
  "Move Through Direct Ground Flow": "로그인 세션의 권한과 직접 데이터 흐름을 확인",
  "Move Through Calculated Ground Route": "로그인 세션의 권한과 계산된 지상 경로를 확인",
  "Command Ground Service": "지상 서비스에 도달하고 명령 권한이 있는지 확인",
  "Read Ground Store": "지상 저장소에 도달하고 자료 읽기 권한이 있는지 확인",
  "Read Reachable Data Store": "도달한 저장소의 자료를 읽을 수 있는지 확인",
  "Write Ground Service": "지상 서비스에 대한 쓰기 권한 확인",
  "Write Reachable Store": "도달한 저장소에 쓸 수 있는지 확인",
  "Command Reaches Writable Unit": "명령이 쓰기 기능을 가진 요소에 도달하는지 확인",
  "Lateral Reach To Writable Unit": "접근한 요소에서 쓰기 기능을 사용할 수 있는지 확인",
  "Reach Software Load Function": "소프트웨어 적재 기능에 도달하는지 확인",
  "Recognize Accepted Export Command": "수락된 명령이 데이터 내보내기 명령인지 확인",
  "Classify Reconnaissance Command Key": "확보한 키가 명령에 쓰이는지 확인",
  "Carry Data Along Direct Flow": "직접 연결된 흐름이 해당 데이터를 전달하는지 확인",
  "Check Uplink Contact And Key Scope": "같은 상향링크에 유효한 키와 RF 프레임 접촉이 있는지 확인",
  "Check Direct Onboard Command Flow": "위성 내부의 직접 명령 흐름 확인",
  "Check Onboard Command Relay Route": "같은 위성 안에서 중계된 명령 경로 확인",
  "Carry Data Along Routed Flow": "연결된 경로가 해당 데이터를 전달하는지 확인",
  "Propulsion Fault Changes Mode": "추진계 고장이 모드 변경으로 이어지는지 확인",
  "Power Fault Changes Mode": "전력계 고장이 모드 변경으로 이어지는지 확인",
};
for (const [kind, name] of [["EM", "전자기"], ["POWER", "전력"], ["THERMAL", "열"]]) {
  helperNames["Observe " + kind + " Side Channel"] = name + " 신호의 관측 조건 확인";
  helperNames["Observe Orbital " + kind + " Side Channel"] = "궤도에서 " + name + " 신호의 관측 조건 확인";
}

const terms: Record<string, string> = {
  service_login: "서비스 로그인", segment_session: "관리망 세션",
  eps: "전력계", power: "전력계", onboard: "탑재 시스템", register: "레지스터",
  rf_frame: "RF 프레임", rf_energy: "RF 에너지", ground_network: "지상망", ground_station: "지상국",
  command_uplink: "상향 명령", source_auth: "송신원 인증", bus_source_auth: "버스 송신원 인증",
  content_encryption: "내용 암호화", partition_isolation: "구획 격리",
};
const resolve = (map: Record<string, string>, key: string) =>
  Object.hasOwn(map, key) ? map[key] : undefined;

export function factTitle(n: Vertex, scope: Scope): string {
  if (n.kind === "AND") {
    if (n.sparta_id) return n.sparta_id + " · " + (n.technique_name || n.label);
    return helperNames[n.label] || n.label;
  }
  const args = n.arguments || [];
  if (!args.length) return n.label;
  const entity = (id: string) => resolve(scope.names, id) || id;
  const name = (i: number) => entity(args[i]);
  const value = (i: number) => resolve(scope.values, args[i]) || resolve(terms, args[i]) || args[i];
  const route = n.route_nodes?.map(entity).join(" → ");
  const flowName = n.flow_ends ? name(0) + " (" + n.flow_ends.map(entity).join(" → ") + ")" : name(0);
  switch (n.predicate) {
    case "entryPoint": return name(0) + "에서 분석 시작";
    case "userSegmentIngress": return name(0) + "에서 " + name(1) + "의 제어 입력 서비스까지 사용자 영역 요청이 도달";
    case "initialMode": return name(0) + "의 시작 모드 · " + value(1);
    case "asset": return name(0) + "의 자산 유형 · " + value(1);
    case "componentOf": return name(1) + "에 속한 요소 · " + name(0);
    case "func": return name(0) + "에서 지원하는 기능 · " + value(1);
    case "role": return name(0) + "의 역할 · " + value(1);
    case "flow": return name(1) + " → " + name(2) + " · " + name(0);
    case "flowKind": return flowName + "의 흐름 유형 · " + value(1);
    case "onboardCommandRoute": return name(0) + " 내부 명령 경로 · " + (route || (name(1) + " → " + name(2)));
    case "onboardCommandDelivery": return name(0) + " 내부 명령 전달 · " + name(1) + " → " + name(2);
    case "carries": return (route || flowName) + "에서 전달하는 데이터 · " + value(1);
    case "stores": return name(0) + "에 저장된 " + name(2) + "의 자료 · " + value(1);
    case "records": return name(0) + "에 기록되는 " + name(1) + "의 데이터 · " + value(2);
    case "publiclyAvailable": return name(0) + "에 관해 공개된 자료 · " + value(1);
    case "flowProtection": return flowName + "의 " + value(1) + " · " + value(2);
    case "hasInterface": return name(0) + "에서 제공하는 인터페이스 · " + value(1);
    case "authProcessorFor": return name(1) + "의 인증 처리 담당 · " + name(0);
    case "operatedBy": return name(0) + "의 운영 주체 · " + name(1);
    case "groundRole": return name(0) + "의 " + name(1) + " 임무 역할 · " + value(2);
    case "initialControl": return "처음부터 보유한 자원 · " + name(0) + " (" + value(1) + ")";
    case "credentialScope": return name(0) + "에 부여된 " + name(1) + " 권한 · " + value(2);
    case "vpnSessionScope":
    case "groundSessionScope":
    case "groundLoginScope": return name(0) + "의 " + name(1) + " 로그인으로 접속 가능한 관리망 · " + name(2);
    case "groundAccess": return name(0) + " → " + name(1) + " · " + value(2);
    case "scopedGroundFoothold": return name(0) + "에서 " + name(1) + "에 확보한 접근 범위 · " + value(2);
    case "uplinkContactWithKey": return name(0) + "의 " + name(2) + " 수신 요소 · " + name(1) + "의 키와 RF 프레임 접촉";
    case "serviceRightScope": return name(0) + "의 " + name(1) + " 이용 범위 · " + value(2);
    case "toolTargetRole": return name(0) + "의 적용 대상 역할 · " + value(1);
    case "procurementOption": return name(1) + "에서 조달 가능한 " + value(2) + " · " + name(0);
    case "safeCallable": return "Safe 모드에서 " + name(0) + "에 허용된 기능 · " + value(1);
    case "safeModeFeature": return "Safe 모드에서 " + name(0) + "에 적용되는 특성 · " + value(1);
    case "scenarioEvent": return name(0) + "에 가정한 사건 · " + value(1);
    case "link": return (route || (name(0) + " → " + name(1))) + " · " + value(3) + " 연결";
    case "groundPath": return (route || (name(0) + " → " + name(1))) + " · 지상 데이터 전달 경로";
    case "physicalOpportunity": return name(0) + "와 " + name(1) + " 사이에 성립하는 조건 · " + value(2);
    case "attackerControls": return "사용 가능한 " + value(1) + " · " + name(0);
    case "groundRoute": return name(0) + "에서 " + name(1) + "까지 지상망으로 도달 가능";
    case "authenticatedAt": return name(1) + "에 " + name(0) + "으로 로그인";
    case "groundCredentialMove": return name(0) + "의 로그인 세션으로 " + name(1) + "에 이동 가능";
    case "groundLateralReach": return name(0) + "에서 " + name(1) + "로 지상망 측면 이동";
    case "groundFoothold": return name(1) + "을 담당하는 " + name(0) + "에 지상 서비스 접근 확보";
    case "groundReadAccess": return name(0) + "에서 " + name(1) + "의 자료 읽기 가능";
    case "groundWriteAccess": return name(1) + " 임무의 " + name(0) + "에 쓰기 가능";
    case "groundCommandAccess": return name(0) + "에서 " + name(1) + " 임무의 명령 제출 가능";
    case "missionCommandSubmission": return name(1) + "을 통한 " + name(0) + " 임무 명령 제출";
    case "writableUnit": return name(0) + "에 탑재된 " + name(1) + "의 설정 쓰기 가능";
    case "onboardValueChanged": return name(0) + "의 " + value(1) + " 값 변경";
    case "attackerDataCopy": return name(2) + "에서 " + name(0) + "의 " + value(1) + " 사본 확보";
    case "knowledge": return name(0) + "에 대해 파악한 정보 · " + value(1);
    case "impact": return name(0) + " · " + value(1);
    default:
      return (n.predicate || n.label) + " · " + args.map((id, i) => resolve(scope.names, id) || value(i)).join(" · ");
  }
}

export function factOrigin(node: Vertex) {
  const sources = node.sources || [];
  if (sources.includes("satval_contact")) return "시나리오 링크 계산";
  if (sources.includes("directed_ground_route")) return "DFD 경로 계산";
  if (sources.some(s => s.includes("attacker"))) return "공격자 가정";
  if (sources.some(s => s.startsWith("system."))) return "DFD 설정";
  if (sources.some(s => s.startsWith("settings."))) return "시나리오 설정";
  return "모델 입력";
}
