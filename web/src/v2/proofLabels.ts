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
  "Associate Service Login With Mission": "Associate the logged-in ground service with its satellite mission",
  "Check Ground Login And Session Scope": "Check entry login and permitted management network for the same credential",
  "Check Legacy VPN Login And Session Scope": "Check legacy login credential and permitted management network",
  "Initial Resource Control": "Check whether the assumed resource is initially held",
  "Reach Ground Service": "Check the route from the entry to the ground service",
  "Log In At Entry": "Log in at the entry with a held credential",
  "Log In At Reachable Ground Service": "Log in at a reachable ground service",
  "Log In After Ground Session Move": "Log in again at the reached ground service",
  "Move Through Direct Ground Flow": "Check session scope and direct data flow",
  "Move Through Calculated Ground Route": "Check session scope and calculated ground route",
  "Command Ground Service": "Check ground-service reach and command permission",
  "Read Ground Store": "Check ground-store reach and read permission",
  "Read Reachable Data Store": "Check whether data can be read from the reached store",
  "Write Ground Service": "Check write permission for the ground service",
  "Write Reachable Store": "Check write permission for the reached store",
  "Command Reaches Writable Unit": "Check whether the command reaches a writable unit",
  "Lateral Reach To Writable Unit": "Check whether a reached unit's write function can be used",
  "Reach Software Load Function": "Check whether software loading is reachable",
  "Recognize Accepted Export Command": "Check whether an accepted command exports data",
  "Classify Reconnaissance Command Key": "Check whether the acquired key is for commands",
  "Carry Data Along Direct Flow": "Check whether the direct flow carries the data",
  "Check Uplink Contact And Key Scope": "Check a valid key and RF frame contact on the same uplink",
  "Check Direct Onboard Command Flow": "Check direct onboard command flow",
  "Check Onboard Command Relay Route": "Check a relayed command route within the satellite",
  "Carry Data Along Routed Flow": "Check whether the routed path carries the data",
  "Propulsion Fault Changes Mode": "Check whether propulsion failure changes the mode",
  "Power Fault Changes Mode": "Check whether power failure changes the mode",
};
for (const [kind, name] of [["EM", "Electromagnetic"], ["POWER", "Power"], ["THERMAL", "Thermal"]]) {
  helperNames["Observe " + kind + " Side Channel"] = "Check " + name.toLowerCase() + " side-channel observation conditions";
  helperNames["Observe Orbital " + kind + " Side Channel"] = "Check orbital " + name.toLowerCase() + " side-channel observation conditions";
}

const terms: Record<string, string> = {
  service_login: "Service login", segment_session: "Management session",
  eps: "Power subsystem", power: "Power subsystem", onboard: "Onboard system", register: "Register",
  rf_frame: "RF frame", rf_energy: "RF energy", ground_network: "Ground network", ground_station: "Ground station",
  command_uplink: "Uplink command", source_auth: "Source authentication", bus_source_auth: "Bus source authentication",
  content_encryption: "Content encryption", partition_isolation: "Partition isolation",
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
    case "entryPoint": return name(0) + " is the analysis entry";
    case "userSegmentIngress": return "A user-segment request from " + name(0) + " reaches the control input service on " + name(1);
    case "initialMode": return name(0) + " · initial mode: " + value(1);
    case "asset": return name(0) + " · asset type: " + value(1);
    case "componentOf": return name(1) + " · component: " + name(0);
    case "func": return name(0) + " · supported function: " + value(1);
    case "role": return name(0) + " · role: " + value(1);
    case "flow": return name(1) + " → " + name(2) + " · " + name(0);
    case "flowKind": return flowName + " · flow type: " + value(1);
    case "onboardCommandRoute": return name(0) + " · onboard command route: " + (route || (name(1) + " → " + name(2)));
    case "onboardCommandDelivery": return name(0) + " · onboard command delivery: " + name(1) + " → " + name(2);
    case "carries": return (route || flowName) + " · carried data: " + value(1);
    case "stores": return name(0) + " stores " + name(2) + " data: " + value(1);
    case "records": return name(0) + " records " + name(1) + " data: " + value(2);
    case "publiclyAvailable": return name(0) + " · public material: " + value(1);
    case "flowProtection": return flowName + " · " + value(1) + ": " + value(2);
    case "hasInterface": return name(0) + " · interface: " + value(1);
    case "authProcessorFor": return name(1) + " · authentication processor: " + name(0);
    case "operatedBy": return name(0) + " · operator: " + name(1);
    case "groundRole": return name(0) + " · mission role for " + name(1) + ": " + value(2);
    case "initialControl": return "Initially held resource · " + name(0) + " (" + value(1) + ")";
    case "credentialScope": return name(0) + " has " + name(1) + " permission: " + value(2);
    case "vpnSessionScope":
    case "groundSessionScope":
    case "groundLoginScope": return name(0) + " · login to " + name(1) + " reaches management network " + name(2);
    case "groundAccess": return name(0) + " → " + name(1) + " · " + value(2);
    case "scopedGroundFoothold": return name(0) + " · access to " + name(1) + ": " + value(2);
    case "uplinkContactWithKey": return name(0) + " · key for " + name(1) + " and RF frame contact at receiver " + name(2);
    case "serviceRightScope": return name(0) + " · service right for " + name(1) + ": " + value(2);
    case "toolTargetRole": return name(0) + " · target role: " + value(1);
    case "procurementOption": return name(1) + " can acquire " + value(2) + " · " + name(0);
    case "safeCallable": return "In Safe mode, " + name(0) + " · allowed function: " + value(1);
    case "safeModeFeature": return "In Safe mode, " + name(0) + " · feature: " + value(1);
    case "scenarioEvent": return name(0) + " · assumed event: " + value(1);
    case "link": return (route || (name(0) + " → " + name(1))) + " · " + value(3) + " link";
    case "groundPath": return (route || (name(0) + " → " + name(1))) + " · ground data path";
    case "physicalOpportunity": return name(0) + " and " + name(1) + " · physical opportunity: " + value(2);
    case "attackerControls": return "Available " + value(1) + " · " + name(0);
    case "groundRoute": return name(1) + " is reachable from " + name(0) + " over the ground network";
    case "authenticatedAt": return "Logged in to " + name(1) + " with credential " + name(0);
    case "groundCredentialMove": return "A login session at " + name(0) + " can reach " + name(1);
    case "groundLateralReach": return "Ground-network lateral movement from " + name(0) + " to " + name(1);
    case "groundFoothold": return "Ground-service access to " + name(0) + " for " + name(1);
    case "groundReadAccess": return "Can read " + name(1) + " data from " + name(0);
    case "groundWriteAccess": return "Can write to " + name(0) + " for mission " + name(1);
    case "groundCommandAccess": return "Can submit mission " + name(1) + " commands from " + name(0);
    case "missionCommandSubmission": return "Mission " + name(0) + " command submitted through " + name(1);
    case "writableUnit": return "Can write configuration on " + name(1) + " aboard " + name(0);
    case "onboardValueChanged": return name(0) + " · " + value(1) + " value changed";
    case "attackerDataCopy": return "Attacker acquired a copy of " + value(1) + " for " + name(0) + " from " + name(2);
    case "knowledge": return name(0) + " · knowledge: " + value(1);
    case "impact": return name(0) + " · " + value(1);
    default:
      return (n.predicate || n.label) + " · " + args.map((id, i) => resolve(scope.names, id) || value(i)).join(" · ");
  }
}

export function factOrigin(node: Vertex) {
  const sources = node.sources || [];
  if (sources.includes("satval_contact")) return "Scenario link calculation";
  if (sources.includes("directed_ground_route")) return "DFD route calculation";
  if (sources.some(s => s.includes("attacker"))) return "Attacker assumptions";
  if (sources.some(s => s.startsWith("system."))) return "DFD settings";
  if (sources.some(s => s.startsWith("settings."))) return "Scenario settings";
  return "Model input";
}
