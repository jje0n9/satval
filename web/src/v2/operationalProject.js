// Presentation for the fixed operational comparison. All proof inputs come
// from the same fixture endpoint used by the comparison page.
export const studyNames = {
  gs1: "모의 지상국", s1: "모의 운용 위성", e1: "지상 운용 단말", g1: "지상국 송수신 모듈",
  c1: "위성 통신 모듈", unit1: "전력 제어 모듈", cred1: "시험 계정", r1: "지상 운용망",
  u1: "임무 상향링크", bus1: "탑재 명령 버스", proof_downlink: "원격측정 하향링크",
};
const name = id => studyNames[id] || id;
const utcField = value => value.replace(/Z$/, "");
const coords = {e1: [77, 84], g1: [239, 84], c1: [239, 275], unit1: [77, 275]};
const flowTypes = {
  intra_segment: "Intra Segment Link", ground_to_ground: "Ground to Ground Communication",
  uplink: "Uplink or Downlink Communication", downlink: "Uplink or Downlink Communication",
};

export async function loadStudyInputs() {
  const response = await fetch("/api/v2/examples/operational-proof/inputs");
  if (!response.ok) throw Error("운용 위성 예시 입력을 불러오지 못했습니다.");
  return response.json();
}

function spacecraftRadio(channel) {
  // The comparison fixture uses one modulation and one waveform per channel.
  const {modulations, waveforms, ...fields} = channel;
  return {...fields, modulation: modulations[0], waveform: waveforms[0]};
}

export function operationalProject({system, settings, orbit}, noContact = false) {
  const groups = system.assets.map(a => ({
    id: a.id, name: name(a.id), kind: a.kind === "satellite" ? "sat" : "ground",
    layout: [8, a.kind === "satellite" ? 192 : 5, 310, 142],
  }));
  const entry = settings.entry_points[0];
  const nodes = system.units.map(u => {
    const [x,y] = coords[u.id];
    // These radios have no declared role or default functions in the reference
    // fixture. A specialized comms stencil would introduce new static facts.
    const st = u.id === entry ? "Ground Segment Command Module Process"
      : u.roles.includes("eps") ? "Space Segment Electrical Power Module Process" : "Generic Space System Process";
    const v = {functions: [...u.functions]};
    if (u.id === entry) {
      for (const r of system.ground_roles.filter(r => r.station === u.asset)) v["role_" + r.satellite] = r.role;
    }
    return {id: u.id, name: name(u.id), st, asset: u.asset, x, y, v};
  });
  const edges = system.flows.map(f => ({
    id: f.id, name: name(f.id), st: flowTypes[f.kind], kind: f.kind,
    from: f.from, to: f.to, data: [...f.carries], bend: ["uplink","downlink"].includes(f.kind) ? -76 : 0, v: {},
  }));
  const profiles = {};
  for (const s of orbit.entities.satellite) {
    profiles[s.id] = {
      line1: s.orbit.tle.line1, line2: s.orbit.tle.line2,
      up: s.rf.uplink_freq, down: s.rf.downlink_freq,
      rf: {uplink_rx: spacecraftRadio(s.rf.uplink_rx), downlink_tx: spacecraftRadio(s.rf.downlink_tx)},
    };
  }
  const ground = orbit.entities.ground_station;
  const operation = settings.station_operations.find(r => r.station === ground.id);
  const {freq: up, ...uplink_tx} = ground.rf.uplink_tx;
  const {freq: down, ...downlink_rx} = ground.rf.downlink_rx;
  profiles[ground.id] = {
    lat: ground.location.lat_deg, lon: ground.location.lon_deg, alt: ground.location.alt_m, up, down,
    mission: operation.satellite, start: utcField(operation.start_utc), end: utcField(operation.end_utc),
    rf: {uplink_tx, downlink_rx},
  };
  const resources = settings.attacker.initial_control.map(({id,type}) => {
    const credential = settings.attacker.credentials.find(c => c.resource === id);
    return {id, name: name(id), type, mode: "held", service: credential?.service, scope: credential?.use};
  });
  return {format: "satval-v2", model: {
    page: "dfd", selected: edges.find(f => f.kind === "uplink").id, groups, nodes, edges,
    scenario: {entry, target: settings.goal.target, goal: settings.goal.technique,
      start: noContact ? "2026-05-14T00:10" : utcField(orbit.time.start_utc),
      end: noContact ? "2026-05-14T00:20" : utcField(orbit.time.end_utc),
      step: orbit.time.step_seconds, modes: {...settings.initial_modes}, profiles,
      frequencies: {...orbit.frequency_map}, los: orbit.isl_constraints.check_earth_los ? "used" : "not_used",
    }, resources, resourceMode: "held", resource: resources[0]?.id || "",
  }};
}
