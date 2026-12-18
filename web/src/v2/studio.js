import { lex } from "./values.js";
import "./studio.css";
import { mountDfd, assetZone, projectDfd } from "./dfdCanvas.jsx";
import {
  assumptionIssue, compileModel, credentialUses, fixedRoles, isMountable,
  isPlatform, isProvider, isService, serviceUses, groundSessionTargets, onboardCommandFlow,
} from "./model.js";
import { renderProof, unmountProof } from "./proof.tsx";
import prelaunchReview from "../../../examples/projects/prelaunch-review.satval-v2.json";
import operationalContact from "../../../examples/projects/operational-contact.satval-v2.json";
import c1d from "../../../examples/projects/c1-d-acidrain-assumption.satval-v2.json";
import c1s from "../../../examples/projects/c1-s.satval-v2.json";
import c2 from "../../../examples/projects/c2-replay-dfd.satval-v2.json";
import c3 from "../../../examples/projects/c3-opsat-evidence.satval-v2.json";
import c4 from "../../../examples/projects/c4-maritime-spoofing-source.satval-v2.json";
import c5 from "../../../examples/projects/c5-spychain-scenario5.satval-v2.json";
const savedProjectsKey = "satval.v2.savedProjects";
function savedProjects() {
  try {
    const rows = JSON.parse(localStorage.getItem(savedProjectsKey) || "[]");
    return Array.isArray(rows) ? rows.filter(row =>
      /^[a-zA-Z0-9-]{1,64}$/.test(row?.id) && typeof row.name === "string" && row.model) : [];
  } catch {
    return [];
  }
}
function fillSavedProjectMenu(root) {
  const list = root.querySelector("#saved-project-list");
  list.replaceChildren();
  const rows = savedProjects().sort((a, b) => b.modified - a.modified);
  root.querySelector("#saved-project-section").hidden = !rows.length;
  for (const row of rows) {
    const link = document.createElement("a");
    link.href = "?saved=" + encodeURIComponent(row.id);
    link.textContent = row.name;
    list.append(link);
  }
}
async function start() {
  const root = document.getElementById("svstudio"),
    body = root.querySelector("#studio-body");
  const query = new URLSearchParams(location.search);
  const exampleId = query.get("example");
  const newId = query.get("new");
  fillSavedProjectMenu(root);
  const savedId = query.get("saved");
  const saved = savedId ? savedProjects().find(row => row.id === savedId) : null;
  if (savedId && !saved) {
    body.textContent = "저장된 프로젝트를 찾을 수 없습니다. 열기에서 다른 프로젝트를 선택하세요.";
    return;
  }
  if (exampleId === "operational-proof") {
    const { showOperationalProof } = await import("./operationalProof.jsx");
    await showOperationalProof(root, body);
    return;
  }
  const examples = new Map([
    ["c1-d", { project: c1d, title: "C1-D · KA-SAT 모뎀" }],
    ["c1-s", { project: c1s, title: "C1-S · KA-SAT 서비스" }],
    ["c2", { project: c2, title: "C2 · 명령 재전송" }],
    ["c3", { project: c3, title: "C3 · OPS-SAT" }],
    ["c4", { project: c4, title: "C4 · 해상 GPS 스푸핑" }],
    ["c5", { project: c5, title: "C5 · SpyChain" }],
    ["prelaunch-review", { project: prelaunchReview, title: "해솔 1호 · 통합시험 예시", link: "#example-link" }],
    ["operational-contact", { project: operationalContact, title: "해솔 2호 · 운용 궤도 예시", link: "#operational-example-link" }],
  ]);
  const noContact = exampleId === "operational-editor" && query.get("window") === "no-contact";
  if (exampleId === "operational-editor") {
    const {loadStudyInputs, operationalProject} = await import("./operationalProject.js");
    examples.set(exampleId, {
      project: operationalProject(await loadStudyInputs(), noContact),
      title: "운용 링크 검증 · 일반 편집기",
    });
  }
  const example = examples.get(exampleId);
  if (example || saved)
    root.querySelector(".mast small").textContent = saved?.name || example.title;
  const {
    fields,
    stencils,
    choice_catalog: C,
    func_groups,
  } = await loadContract();
  const meta = new Map(stencils.map((item) => [item.stencil, item])),
    fieldMap = new Map(fields.map((item) => [item.id, item]));
  const flowTypes = {
    generic: "Generic Space System Data Flow",
    intra_segment: "Intra Segment Link",
    crosslink: "Crosslink Communication",
    uplink: "Uplink or Downlink Communication",
    downlink: "Uplink or Downlink Communication",
    ground_to_ground: "Ground to Ground Communication",
    user_io: "User IO",
    environment_signal: "Space Environment Signals",
  };
  const comm = "Space Segment Communication Module Process",
    cdh = "Space Segment Command and Data Handling Module Process",
    groundRadio = "Ground Segment Transmission and Reception Module Process";
  // SPACE.tb7 GenericElements, in template order. Each root is itself placeable.
  const paletteFamilies = [
    ["Generic Space System Process", "프로세스", "proc"],
    ["Generic Space System Data Store", "데이터 저장소", "store"],
    ["Generic External Entity", "외부 주체", "external"],
    ["Generic Space System Data Flow", "데이터 흐름", "flow"],
    ["Generic Trust Line Boundary", "신뢰 경계선"],
    ["Generic Trust Border Boundary", "신뢰 경계 영역"],
    ["Free Text Annotation", "텍스트 주석"],
  ];
  const paletteRoots = new Set(paletteFamilies.map(([s]) => s));
  const openFamilies = new Set([paletteFamilies[0][0]]);
  const searchCollapsed = new Set();
  const shortName = {
    [comm]: "위성 통신 모듈",
    [cdh]: "C&DH",
    [groundRadio]: "지상 송수신 모듈",
    "Generic Space System Process": "일반 프로세스",
    "Generic Space System Data Store": "일반 저장소",
    "Generic Space System Data Flow": "일반 데이터 흐름",
    "Generic External Entity": "외부 주체",
    Database: "Database",
    "Crosslink Communication": "Crosslink",
    "Uplink or Downlink Communication": "Uplink / Downlink",
    "Intra Segment Link": "내부 버스",
  };
  const displayType = (name) =>
    shortName[name] ||
    name
      .replace(/^Space Segment |^Ground Segment |^User Segment /, "")
      .replace(/ Module Proces[s]?$/, "");
  function shape(st) {
    if (Object.values(flowTypes).includes(st)) return "flow";
    if (
      ["Generic Space System Data Store", "Database", "File System"].includes(
        st,
      )
    )
      return "store";
    if (st.includes("Boundary")) return "bound";
    if (st.includes("Process") || st.endsWith("Proces") || st === "Boot Loader")
      return "proc";
    return "external";
  }
  const groupLabel = {
    process_action: "임무 기능",
    sensor_function: "센서 기능",
    monitor_log_fdir: "감시·기록·고장 복구",
    update_load: "적재·업데이트",
    safe_action: "Safe에서 허용되는 동작",
    physical_interface: "물리 인터페이스",
    safe_flow_behavior: "Safe에서 달라지는 흐름",
    flow_content: "전달 데이터",
  };
  const tx = (x) => lex[x] || String(x).replaceAll("_", " "),
    esc = (x) =>
      String(x ?? "").replace(
        /[&<>"']/g,
        (c) =>
          ({
            "&": "&amp;",
            "<": "&lt;",
            ">": "&gt;",
            '"': "&quot;",
            "'": "&#39;",
          })[c],
      );
  const makeNode = (id, st, name, asset, x, y) => ({
    id,
    st,
    name,
    asset,
    x,
    y,
    v: {},
  });
  function initial() {
    const nodes = [
      makeNode("com", comm, "COMMS A", "a", 94, 122),
      makeNode("cdh", cdh, "C&DH", "a", 222, 122),
      makeNode("peer", comm, "COMMS B", "b", 423, 122),
      makeNode("gs", groundRadio, "GS Tx/Rx", "g", 93, 315),
      makeNode("db", "Database", "임무 DB", "g", 378, 315),
    ];
    nodes[4].v.stock = [{ kind: "command_history", subject: "a", origin: "" }];
    const edge = (id, name, kind, from, to, data, bend) => ({
      id,
      name,
      st: flowTypes[kind],
      kind,
      from,
      to,
      data,
      bend,
      v: {},
    });
    return {
      page: "dfd",
      selected: "db",
      groups: [
        { id: "a", name: "위성 A", kind: "sat" },
        { id: "b", name: "위성 B", kind: "sat" },
        { id: "g", name: "임무 지상국", kind: "ground" },
      ],
      nodes,
      edges: [
        edge("up", "Uplink", "uplink", "gs", "com", ["command"], -32),
        edge(
          "down",
          "Downlink",
          "downlink",
          "com",
          "gs",
          ["status_event"],
          -32,
        ),
        edge(
          "bus",
          "Command bus",
          "intra_segment",
          "com",
          "cdh",
          ["command"],
          0,
        ),
        edge(
          "cross",
          "Crosslink",
          "crosslink",
          "com",
          "peer",
          ["telemetry"],
          -72,
        ),
        edge(
          "log",
          "상태 기록",
          "ground_to_ground",
          "gs",
          "db",
          ["status_event"],
          0,
        ),
      ],
      scenario: {
        entry: "gs",
        target: "a",
        goal: "IMP-0007",
        start: "2026-05-14T00:00",
        end: "2026-05-14T12:00",
        step: 300,
        profiles: {},
        modes: { a: "operational", b: "operational" },
      },
      resources: [],
      resource: "",
      resourceMode: "held",
    };
  }
  function blank() {
    return {
      page: "dfd",
      selected: "",
      groups: [],
      nodes: [],
      edges: [],
      scenario: {
        entry: "",
        target: "",
        goal: "",
        link_mode: "on",
        start: "",
        end: "",
        step: 60,
        profiles: {},
        modes: {},
        frequencies: {},
      },
      resources: [],
      resource: "",
      resourceMode: "held",
    };
  }
  if (newId) root.querySelector(".mast small").textContent = "새 프로젝트";
  let m = saved ? structuredClone(saved.model) : example ? structuredClone(example.project.model) : newId ? blank() : initial(),
    scopePick = "",
    search = "",
    template = "",
    pending = null,
    notice = "";
  let scenarioStep = "basics";
  let selectedIds = new Set(m.selected ? [m.selected] : []);
  const byId = (id) =>
      [...m.nodes, ...m.edges, ...m.groups].find((n) => n.id === id),
    satellites = () => m.groups.filter((g) => g.kind === "sat"),
    selected = () => byId(m.selected);
  const id = (prefix) => prefix + "_" + Math.random().toString(36).slice(2, 10);
  const option = (value, label, current) =>
    '<option value="' +
    esc(value) +
    '"' +
    (value === current ? " selected" : "") +
    ">" +
    esc(label) +
    "</option>";
  const select = (label, key, values, current, blank) =>
    '<label class="field">' +
    esc(label) +
    '<select data-key="' +
    esc(key) +
    '">' +
    (blank !== undefined ? option("", blank, current) : "") +
    values
      .map((v) =>
        Array.isArray(v)
          ? option(v[0], v[1], current)
          : option(v, tx(v), current),
      )
      .join("") +
    "</select></label>";
  const input = (label, key, value, type = "text", step = type === "datetime-local" ? 60 : null) =>
    '<label class="field">' +
    esc(label) +
    '<input type="' +
    type +
    '" data-key="' +
    esc(key) +
    '"' + (step === null ? "" : ' step="' + esc(step) + '"') + ' value="' +
    esc(value) +
    '"></label>';
  const choices = (key, label, values, stored) =>
    "<details><summary>" +
    esc(label) +
    " · " +
    stored.length +
    (key === "public" ? "개 선택" : "") +
    "</summary>" +
    values
      .map(
        (value) =>
          '<label class="tick"><input type="checkbox" data-list="' +
          key +
          '" value="' +
          esc(value) +
          '"' +
          (stored.includes(value) ? " checked" : "") +
          ">" +
          esc(
            key === "mount"
              ? m.resources.find((r) => r.id === value)?.name || value
              : key === "modules"
                ? m.nodes.find((n) => n.id === value)?.name || value
              : tx(value),
          ) +
          "</label>",
      )
      .join("") +
    "</details>";
  const pairs = (rows) => rows.map((row) => [row.id, row.name]);
  const button = (key, text, main = false) =>
    '<button type="button" class="' +
    (main ? "mainbtn" : "ctl") +
    '" data-do="' +
    key +
    '">' +
    esc(text) +
    "</button>";
  const footer = (target, label) =>
    '<div class="foot"><small>' +
    {
      dfd: "설계 모델",
      scenario: "분석 환경",
      actor: "초기 자원",
      result: "입력 검토",
    }[m.page] +
    "</small>" +
    button("page-" + target, label, true) +
    "</div>";
  const quiet = (text) => '<p class="quiet">' + esc(text) + "</p>";
  let draftKey = saved ? "satval.v2.savedDraft." + saved.id : example ? "satval.v2.example." + exampleId + (exampleId === "c1-d" ? ".v6" : exampleId === "c5" ? ".v6" : "") + (noContact ? ".no-contact" : "") : newId ? "satval.v2.newDraft." + newId : "satval.v2.project";
  let draftStorage = saved || example ? sessionStorage : localStorage;
  let activeSavedId = saved?.id || null;
  let report = null,
    busy = false,
    runFault = "",
    revision = 0;
  function modelKey() {
    return JSON.stringify([
      m.groups.map(({ layout, ...g }) => g),
      m.nodes.map(({ x, y, size, ...n }) => n),
      m.edges.map(
        ({ bend, route_offset, source_handle, target_handle, ...e }) => e,
      ),
      m.resources,
      m.scenario,
    ]);
  }
  let lastKey = "";
  const undoContentKey = () => JSON.stringify([m.groups, m.nodes, m.edges, m.resources, m.scenario]);
  let undoStates = [], undoKey = "";
  function resetUndo() {
    undoStates = [structuredClone(m)];
    undoKey = undoContentKey();
  }
  function store(recordUndo = true) {
    const nextUndoKey = undoContentKey();
    if (recordUndo && nextUndoKey !== undoKey) {
      undoStates.push(structuredClone(m));
      if (undoStates.length > 80) undoStates.shift();
      undoKey = nextUndoKey;
    }
    const k = modelKey();
    if (lastKey !== k) {
      lastKey = k;
      revision++;
      report = null;
      runFault = "";
    }
    try {
      draftStorage.setItem(draftKey, JSON.stringify(m));
    } catch {
      notice = "브라우저 저장 공간이 부족합니다. 내보내기에서 프로젝트 JSON을 저장하세요.";
    }
  }
  function restoreDraft() {
    const raw = draftStorage.getItem(draftKey);
    if (raw) {
      try {
        const v = JSON.parse(raw);
        checkModel(v);
        if (example?.project === c1d && v.caseStudy?.id === "C1-D" &&
            (v.caseStudy.revision || 0) < c1d.model.caseStudy.revision)
          updateC1dDraft(v);
        if (example?.project === c1s && v.caseStudy?.id === "C1-S" &&
            (v.caseStudy.revision || 0) < c1s.model.caseStudy.revision) {
          if (!Object.keys(v.scenario.profiles || {}).length)
            v.scenario.link_mode = "off";
          v.caseStudy = structuredClone(c1s.model.caseStudy);
        }
        if (example?.project === c2 && v.caseStudy?.id === "C2" &&
            (v.caseStudy.revision || 0) < c2.model.caseStudy.revision) {
          if (!v.scenario.start && !v.scenario.end)
            v.scenario.link_mode = "off";
          v.caseStudy = structuredClone(c2.model.caseStudy);
          if (v.scenario.entry === "ground_radio") v.scenario.entry = "sat_comms";
          for (const resource of c2.model.resources)
            if (!v.resources.some(r => r.id === resource.id)) v.resources.push(structuredClone(resource));
          for (const edge of c2.model.edges)
            if (!v.edges.some(e => e.id === edge.id)) v.edges.push(structuredClone(edge));
          if (!v.resource) v.resource = c2.model.resource;
        }
        if (example?.project === c5 && v.caseStudy?.id === "C5" &&
            (v.caseStudy.revision || 0) < c5.model.caseStudy.revision) {
          if (!v.scenario.goal) {
            v.scenario.goal = c5.model.scenario.goal;
            v.scenario.target = c5.model.scenario.target;
            v.scenario.goal_flow = c5.model.scenario.goal_flow;
            v.scenario.goal_data = c5.model.scenario.goal_data;
          }
          if (!v.scenario.event) {
            v.scenario.event = c5.model.scenario.event;
            v.scenario.event_target = c5.model.scenario.event_target;
            v.scenario.event_basis = c5.model.scenario.event_basis;
          }
          if (v.scenario.event === c5.model.scenario.event && !v.scenario.event_basis)
            v.scenario.event_basis = c5.model.scenario.event_basis;
          v.caseStudy = structuredClone(c5.model.caseStudy);
          for (const group of c5.model.groups)
            if (!v.groups.some(g => g.id === group.id)) v.groups.push(structuredClone(group));
          for (const resource of c5.model.resources)
            if (!v.resources.some(r => r.id === resource.id)) v.resources.push(structuredClone(resource));
        }
        m = v;
      } catch {
        notice = "저장된 초안을 읽지 못했습니다.";
      }
    }
    lastKey = modelKey();
  }
  function updateC1dDraft(draft) {
    const source = c1d.model;
    const oldRevision = draft.caseStudy.revision || 0;
    if (!draft.caseStudy.historicalGoal && !draft.scenario.goal &&
        draft.scenario.entry === source.scenario.entry && draft.scenario.target === source.scenario.target)
      draft.scenario.goal = source.scenario.goal;
    draft.caseStudy = structuredClone(source.caseStudy);
    if (oldRevision < 6 && !draft.resources.some(r => r.id === "acidrain_payload")) {
      const acidrain = source.resources.find(r => r.id === "acidrain_payload");
      if (acidrain) draft.resources.push(structuredClone(acidrain));
    }
    if (oldRevision >= 3) return;
    if (oldRevision < 2) updateC1dTopology(draft, source);
    const login = draft.resources.find(r => r.id === "vpn_login");
    const standardFlow = draft.edges.some(e => e.id === "management_session" && e.from === "turin_vpn" && e.to === "modem_management");
    if (login?.type === "credential" && login.mode === "held" && login.service === "turin_vpn" &&
        login.scope === "login" && login.sessionTarget === undefined && standardFlow &&
        groundSessionTargets(login, draft).some(n => n.id === "modem_management")) {
      const original = source.resources.find(r => r.id === login.id);
      login.sessionTarget = original.sessionTarget;
      login.evidence = structuredClone(original.evidence);
    }
  }
  function updateC1dTopology(draft, source) {
    const area = draft.groups.find(g => g.id === "turin");
    if (!area) return;
    const vpn = draft.nodes.find(n => n.id === "turin_vpn");
    if (vpn) vpn.evidence = structuredClone(source.nodes.find(n => n.id === vpn.id).evidence);
    if (JSON.stringify(area.layout) === "[12,18,388,125]")
      area.layout = [...source.groups.find(g => g.id === area.id).layout];
    const subscribers = draft.groups.find(g => g.id === "subscribers");
    if (JSON.stringify(subscribers?.layout) === "[112,216,185,112]")
      subscribers.layout = [...source.groups.find(g => g.id === subscribers.id).layout];
    const ids = new Set([...draft.nodes, ...draft.groups, ...draft.edges, ...draft.resources].map(o => o.id));
    if (ids.has("modem_management")) return;
    draft.nodes.push(structuredClone(source.nodes.find(n => n.id === "modem_management")));
    const units = new Set(draft.nodes.map(n => n.id));
    for (const e of source.edges.filter(e => e.from === "modem_management" || e.to === "modem_management"))
      if (units.has(e.from) && units.has(e.to) && !ids.has(e.id)) draft.edges.push(structuredClone(e));
  }
  function changePage(page, pick = "") {
    m.page = page;
    scopePick = pick;
    template = "";
    pending = null;
    notice = "";
    draw();
    store();
  }
  let canvas = null;
  function closeCanvas() {
    canvas?.unmount();
    canvas = null;
  }
  function draw() {
    unmountProof();
    root
      .querySelectorAll("[data-page]")
      .forEach((b) =>
        b.setAttribute(
          "aria-current",
          b.dataset.page === m.page ? "page" : "false",
        ),
      );
    root.querySelector("#studio-heading").textContent = {
      dfd: "시스템 DFD",
      scenario: "시나리오",
      actor: "공격자 가정",
      result: "공격 그래프",
    }[m.page];
    root.querySelector("#studio-count").textContent =
      m.page === "dfd"
        ? m.nodes.length + "개 요소 · " + m.edges.length + "개 흐름"
        : "모델 검토";
    if (m.page !== "dfd") closeCanvas();
    if (m.page !== "dfd" || !canvas)
      body.innerHTML = {
        dfd: dfdView,
        scenario: scenarioView,
        actor: actorView,
        result: resultView,
      }[m.page]();
    if (m.page === "dfd") {
      const switchButton = body.querySelector(".link-mode-switch");
      if (switchButton) {
        const on = (m.scenario.link_mode || "on") === "on";
        switchButton.setAttribute("aria-checked", String(on));
        switchButton.querySelector(".link-mode-state").textContent = on ? "ON" : "OFF";
      }
      const choosing = Boolean(scopePick);
      body.querySelector(".edit-dock").hidden = choosing;
      body.querySelector(".edit-tools").hidden = choosing;
      const scope = body.querySelector(".scope-dock");
      scope.hidden = !choosing;
      const next = body.querySelector(".foot button");
      next.dataset.do = choosing ? "page-scenario" : "start-scope";
      next.textContent = choosing ? "시나리오로 →" : "DFD 확정 · 범위 선택";
      if (choosing) scope.innerHTML = scopePanel();
      else {
        shelf();
        inspector();
      }
      paint();
    }
    if (m.page === "result" && report?.graph?.reachable)
      renderProof(body.querySelector(".proof-root"), report.graph, {
        entryId: m.scenario.entry,
        entryName: byId(m.scenario.entry)?.name || m.scenario.entry,
        targetName: byId(m.scenario.target)?.name || m.scenario.target,
        targetId: m.scenario.target,
        goalTitle: goalLabel(m.scenario.goal),
        names: Object.fromEntries([...m.resources, ...m.groups, ...m.nodes, ...m.edges].map(o => [o.id, o.name])),
        values: lex,
      }, projectDfd(m, shape, tx), report.priority);
  }
  function dfdView() {
    const linkMode = m.scenario.link_mode || "on";
    return (
      '<div class="work"><section class="drawing"><div class="mapbar"><strong>임무 구성도</strong><div class="actions edit-tools">' +
      '<span class="link-mode-label">접촉 계산</span><button type="button" class="link-mode-switch" data-do="toggle-link-mode" role="switch" aria-checked="' +
      (linkMode === "on") + '" aria-label="시간·궤도 기반 접촉 계산" title="ON: 시간·궤도 기반 계산, OFF: DFD 링크만 사용"><span class="link-mode-state">' +
      linkMode.toUpperCase() + '</span><span class="link-mode-track"><span class="link-mode-thumb"></span></span></button>' +
      button("asset-sat", "+ 위성") +
      button("asset-ground", "+ 지상국") +
      button("cancel", pending ? "배치 취소" : "선택 모드") +
      '</div></div><div class="surface" id="studio-surface"></div><p class="status" aria-live="polite" id="studio-status"></p></section><div class="dock-width-resizer" role="separator" aria-label="캔버스와 속성 영역 너비 조절" aria-orientation="vertical" tabindex="0"></div><aside class="dock edit-dock"><div class="panetitle"><h3>스텐실</h3><small>' +
      stencils.length +
      '종</small></div><div class="search"><input aria-label="스텐실 검색" placeholder="스텐실 검색" id="studio-search" value="' +
      esc(search) +
      '"></div><div class="shelf" id="studio-list"></div><div class="dock-height-resizer" role="separator" aria-label="스텐실과 속성 영역 높이 조절" aria-orientation="horizontal" tabindex="0"></div><div class="panetitle"><h3>속성</h3><small id="studio-scope"></small></div><div class="props" id="studio-inspector"></div></aside><aside class="dock scope-dock" aria-label="DFD 범위 선택" hidden></aside></div>' +
      footer("scenario", "시나리오 →")
    );
  }
  function shelf() {
    const q = search.trim().toLowerCase();
    const matches = (s) => (s + " " + displayType(s)).toLowerCase().includes(q);
    const row = (s, label) =>
      '<button type="button" draggable="true" data-st="' +
      esc(s) +
      '" title="' +
      esc(s) +
      '" aria-label="' +
      esc(s) +
      '" aria-pressed="' +
      (template === s) +
      '"><span class="glyph ' +
      (s === "Generic Trust Line Boundary"
        ? "boundary-line"
        : s === "Free Text Annotation"
          ? "annotation"
          : shape(s)) +
      '" aria-hidden="true"></span>' +
      esc(label) +
      "</button>";
    const html = paletteFamilies
      .map(([base, label, kind], i) => {
        const familyMatch = matches(base) || label.includes(q);
        const children = kind
          ? stencils
              .map((s) => s.stencil)
              .filter(
                (s) =>
                  !paletteRoots.has(s) &&
                  shape(s) === kind &&
                  (familyMatch || matches(s)),
              )
          : [];
        if (!familyMatch && !children.length) return "";
        const open = q ? !searchCollapsed.has(base) : openFamilies.has(base);
        const toggle = children.length
          ? '<button type="button" class="branch-toggle" data-family="' +
            esc(base) +
            '" aria-label="' +
            esc(label + " 하위 스텐실") +
            '" aria-expanded="' +
            open +
            '" aria-controls="family-' +
            i +
            '"><span aria-hidden="true">▸</span></button>'
          : '<span class="branch-spacer"></span>';
        return (
          '<div class="family-row">' +
          toggle +
          row(base, label) +
          "</div>" +
          (children.length
            ? '<div class="family-children" id="family-' +
              i +
              '"' +
              (open ? "" : " hidden") +
              ">" +
              children.map((s) => row(s, displayType(s))).join("") +
              "</div>"
            : "")
        );
      })
      .join("");
    root.querySelector("#studio-list").innerHTML =
      html || quiet("검색 결과 없음");
  }
  function zone(g) {
    return assetZone(g, m.groups);
  }
  function origin(group) {
    let [x, y, w, h] = zone(group);
    return [x + w / 2, y + h / 2 + 10];
  }
  function groupAt(x, y) {
    return m.groups.find((g) => {
      const [l, t, w, h] = zone(g);
      return x >= l && x <= l + w && y >= t && y <= t + h;
    });
  }
  function canConnect(from, to) {
    const terminal = (id) =>
      m.nodes.some(
        (n) =>
          n.id === id &&
          shape(n.st) !== "bound" &&
          n.st !== "Free Text Annotation",
      );
    return from !== to && terminal(from) && terminal(to);
  }
  function addFlow(from, to, spec, handles = {}) {
    const edge = {
      ...structuredClone(spec),
      id: globalId("flow"),
      from,
      to,
      ...handles,
    };
    if (
      edge.st === flowTypes.uplink &&
      !edge.kindEdited &&
      byId(byId(from).asset)?.kind === "sat" &&
      byId(byId(to).asset)?.kind === "ground"
    )
      edge.kind = "downlink";
    m.edges.push(edge);
    return edge.id;
  }
  function connectPorts(c) {
    if (!canConnect(c.source, c.target)) return;
    const spec =
      template && shape(template) === "flow"
        ? draft
        : newDraft(flowTypes.generic);
    const id = addFlow(c.source, c.target, spec, {
      source_handle: c.sourceHandle,
      target_handle: c.targetHandle,
    });
    pending = null;
    chooseObject(id);
  }
  function paint() {
    if (!canvas)
      canvas = mountDfd(root.querySelector("#studio-surface"), {
        shape,
        modeLabel: tx,
        select: chooseObject,
        selectMultiple: toggleSelection,
        connect: connectPorts,
        canConnect,
        changed(op) {
          if (
            op.positions &&
            Object.keys(op.positions).length === 1 &&
            !pending
          ) {
            chooseObject(Object.keys(op.positions)[0]);
          } else {
            if (!op.viewport) paint();
            store();
          }
        },
      });
    canvas.render(m, Boolean(scopePick), [...selectedIds]);
    if (scopePick) {
      root.querySelector("#studio-status").textContent = notice || (scopePick === "entry"
        ? "공격자가 처음 접근할 DFD 요소를 선택하세요. 선택만으로 장악이 성립하지는 않습니다."
        : "캔버스에서 목표로 삼을 자산 또는 구성요소를 선택하세요.");
      return;
    }
    root.querySelector('[data-do="cancel"]').textContent = pending
      ? "배치 취소"
      : "선택 모드";
    root.querySelector("#studio-status").textContent =
      notice ||
      (pending
        ? shape(template) === "flow"
          ? pending.from
            ? "도착 요소를 선택하세요."
            : "출발 요소를 선택하세요."
          : "캔버스에서 배치할 위치를 선택하세요."
        : "요소나 화살표를 선택하면 오른쪽에 속성이 표시됩니다.");
  }
  let draft = null;
  function newDraft(st) {
    const segment = st.startsWith("Ground Segment")
      ? "ground"
      : st.startsWith("Space Segment")
        ? "sat"
        : st.startsWith("User Segment")
          ? "user_segment"
          : null;
    return {
      name: displayType(st),
      st,
      asset: (m.groups.find((g) => g.kind === segment) || m.groups[0]).id,
      kind: Object.keys(flowTypes).find((k) => flowTypes[k] === st),
      data: [],
      v: {},
    };
  }
  function editObj() {
    return template ? draft : selected();
  }
  function optsFor(object) {
    return meta.get(object?.st)?.field_groups || [];
  }
  function commandRouteFields(edge) {
    const saved = edge.v.commandRoutes || [];
    if (!saved.length && !onboardCommandFlow(m, edge)) return "";
    const fields = [];
    for (const [index, legs] of [...saved, []].entries()) {
      const seen = new Set([edge.from, edge.to]);
      let nextFrom = edge.to;
      for (let step = 0; step <= legs.length; step++) {
        const current = legs[step] || "";
        const candidates = m.edges.filter(e => e.from === nextFrom && !seen.has(e.to) && onboardCommandFlow(m, e));
        if (!current && !candidates.length) break;
        const options = candidates.map(e => [e.id, e.name + " → " + byId(e.to).name]);
        if (current && !candidates.some(e => e.id === current))
          options.push([current, current + " · 경로 확인 필요"]);
        fields.push(select("경로 " + (index + 1) + " · 다음 명령 흐름", "cmdRoute." + index + "." + step,
          options, current, current ? "여기서 종료" : "추가할 흐름 선택"));
        const selected = candidates.find(e => e.id === current);
        if (!selected) break;
        nextFrom = selected.to;
        seen.add(nextFrom);
      }
    }
    return fields.length ? '<fieldset><legend>동일 명령 전달 경로</legend>' +
      quiet("입출력이 하나씩인 데이터 전달 요소는 자동으로 연결됩니다. 분기점에서는 실제로 명령을 이어 보내는 흐름을 선택하세요.") +
      fields.join("") + "</fieldset>" : "";
  }
  const storeKinds = () => C.data_kinds;
  function modeField(g, showOptions = false) {
    const value = m.scenario.modes[g.id];
    if (showOptions)
      return (
        '<fieldset class="mode-picker"><legend>위성 시작 모드</legend><div>' +
        C.initial_modes
          .map(
            (mode) =>
              '<label><input type="radio" name="satellite-start-mode" data-key="mode.' +
              esc(g.id) +
              '" value="' +
              esc(mode) +
              '"' +
              (mode === value ? " checked" : "") +
              ">" +
              esc(tx(mode)) +
              "</label>",
          )
          .join("") +
        "</div></fieldset>"
      );
    return select(
      "위성 시작 모드",
      "mode." + g.id,
      C.initial_modes,
      value,
      value ? undefined : "미지정",
    );
  }
  function supportedSafeActions(o) {
    // These design actions have a Safe policy but no independent func/2 entry.
    const propulsion = [
      ...(fixedRoles[o.st] || []),
      ...(o.v.roles || []),
    ].includes("propulsion");
    return C.safe_callable.filter(
      (a) =>
        a === "safe_recovery" ||
        (a === "propulsion_parameter_edit" && propulsion),
    );
  }
  function eligibleSafeActions(o) {
    const supported = new Set([
      ...(o.v.functions || []),
      ...(o.v.supported_actions || o.v.safe_actions || []).filter((a) =>
        supportedSafeActions(o).includes(a),
      ),
    ]);
    return C.safe_callable.filter((a) => supported.has(a));
  }
  function inspector() {
    const o = editObj(),
      panel = root.querySelector("#studio-inspector");
    if (!panel) return;
    if (!template && selectedIds.size > 1) {
      root.querySelector("#studio-scope").textContent = selectedIds.size + "개 선택";
      panel.innerHTML = quiet("Ctrl을 누른 채 요소나 흐름을 클릭해 선택을 바꿀 수 있습니다.") +
        button("delete-selection", "선택한 항목 삭제");
      return;
    }
    if (!o) {
      root.querySelector("#studio-scope").textContent = "";
      panel.innerHTML = quiet("속성을 볼 요소나 흐름을 선택하세요.");
      return;
    }
    root.querySelector("#studio-scope").textContent = template
      ? "배치할 스텐실"
      : o.st
        ? "선택한 요소"
        : "자산 그룹";
    if (!o.st) {
      panel.innerHTML =
        input("자산 이름", "name", o.name) +
        (o.kind === "sat"
          ? ""
          : select(
              "자산 유형",
              "groupKind",
              [
                ["ground", "지상국"],
                ["ground_service", "지상 서비스 영역"],
                ["supplier", "공급기관"],
                ["partner", "협력기관"],
                ["user_segment", "사용자 영역"],
              ],
              o.kind,
            )) +
        (o.kind === "sat"
          ? modeField(o, true) + button("page-scenario", "시나리오 열기")
          : "");
      return;
    }
    const groups = optsFor(o),
      v = o.v;
    let h =
      '<div class="selectedname">' +
      esc(displayType(o.st)) +
      '</div><div class="type">' +
      esc(o.st) +
      "</div>" +
      input("표시 이름", "name", o.name);
    if (template) h += quiet(shape(o.st) === "flow"
      ? "출발 요소와 도착 요소를 차례로 클릭하세요."
      : "캔버스의 원하는 위치를 클릭하거나 스텐실을 더블클릭해 배치하세요.");
    if (shape(o.st) === "flow") {
      if (!template) h += quiet(byId(o.from).name + " → " + byId(o.to).name);
      h +=
        select("흐름 유형", "kind", C.flow_kinds, o.kind) +
        choices("data", "전달 데이터", C.data_kinds, o.data);
      if (!template) h += commandRouteFields(o);
      if (groups.includes("command_auth") && o.data.includes("command"))
        h += select(
          "명령 인증",
          "v.command_auth",
          ["unknown", "used", "not_used"],
          v.command_auth || "unknown",
        );
      if (groups.includes("content_encryption"))
        h += select(
          "내용 암호화",
          "v.content_encryption",
          ["unknown", "used", "not_used"],
          v.content_encryption || "unknown",
        );
      if (groups.includes("bus_integrity"))
        h +=
          select(
            "버스 송신원 인증",
            "v.bus_integrity",
            ["unknown", "used", "not_used"],
            v.bus_integrity || "unknown",
          ) +
          select(
            "버스 파티션 간 격리",
            "v.partition_isolation",
            ["unknown", "used", "not_used"],
            v.partition_isolation || "unknown",
          );
      if (groups.includes("rf_link_class"))
        h += select(
          "RF 대역 · 광",
          "v.medium",
          ["unknown", "vhf", "uhf", "s", "l", "x", "ka", "optical"],
          v.medium || "unknown",
        );
      if (
        groups.includes("safe_flow_behavior") &&
        (o.kind === "downlink" || o.data.includes("command"))
      )
        h += choices(
          "safe",
          "Safe에서 달라지는 흐름",
          C.safe_flow_behavior,
          v.safe || [],
        );
    } else if (o.st !== "Free Text Annotation") {
      h += select("소속 자산", "asset", pairs(m.groups), o.asset);
      const owner = byId(o.asset);
      if (owner?.kind === "sat" && shape(o.st) !== "bound")
        h +=
          '<div class="mode-context"><span>소속 위성 시작 모드<br><strong>' +
          esc(owner.name) +
          " · " +
          esc(tx(m.scenario.modes[owner.id] || "미지정")) +
          "</strong></span>" +
          (template ? "" : button("owner-properties", "위성 속성")) +
          "</div>";
      const defaults =
        o.st === comm ? ["command_receive", "telemetry_transmit"] : [];
      if (defaults.length)
        h +=
          '<div class="note"><strong>기본 기능 · 자동 적용</strong><br>' +
          defaults.map(tx).join(" · ") +
          "</div>";
      if (o.st === groundRadio)
        h += '<div class="note">기본 기능 · RF 송신 및 수신</div>';
      const defaultRoles = fixedRoles[o.st] || [];
      if (defaultRoles.length)
        h += quiet("기본 역할 · " + defaultRoles.map(tx).join(" · "));
      const optionalRoles = (C.roles_by_stencil[o.st] || []).filter(
        (r) => !defaultRoles.includes(r),
      );
      if (optionalRoles.length)
        h += choices("roles", "선택 역할", optionalRoles, v.roles || []);
      if (groups.includes("store_inventory")) {
        h +=
          "<h3>저장 데이터</h3>" +
          (v.stock || [])
            .map(
              (row, i) =>
                '<div class="record">' +
                select(
                  "데이터 종류",
                  "stock." + i + ".kind",
                  storeKinds(),
                  row.kind,
                ) +
                select(
                  "공개 범위",
                  "stock." + i + ".scope",
                  ["unknown", "public", "restricted"],
                  row.scope || "unknown",
                ) +
                select(
                  "자료가 가리키는 자산",
                  "stock." + i + ".subject",
                  pairs(m.groups),
                  row.subject,
                  "미지정",
                ) +
                ([
                  "command_history",
                  "bus_frame",
                  "accepted_command_pdu",
                  "accepted_data_export_command",
                ].includes(row.kind)
                  ? select(
                      "기록 원본 흐름",
                      "stock." + i + ".origin",
                      pairs(m.edges),
                      row.origin,
                      "미확인",
                    )
                  : "") +
                button("del-stock-" + i, "항목 삭제") +
                "</div>",
            )
            .join("") +
          button("add-stock", "+ 데이터 추가");
      }
      const available = (C.functions_by_stencil[o.st] || []).filter(
        (x) => !defaults.includes(x),
      );
      for (const key of [
        "process_action",
        "sensor_function",
        "monitor_log_fdir",
        "update_load",
      ]) {
        if (!groups.includes(key)) continue;
        const vals = available.filter(
          (f) => (func_groups[f] || "process_action") === key,
        );
        if (
          !vals.length &&
          key === "monitor_log_fdir" &&
          groups.includes("store_inventory")
        ) {
          h += quiet(
            "로그와 버스 기록은 저장 데이터에 대상 자산과 함께 추가하세요.",
          );
          continue;
        }
        if (vals.length)
          h += choices(
            "functions",
            groupLabel[key],
            vals,
            (v.functions || []).filter((f) => vals.includes(f)),
          );
      }
      if (groups.includes("safe_action")) {
        const extra = supportedSafeActions(o);
        if (extra.length)
          h += choices(
            "supported_actions",
            "복구·정비 지원 동작",
            extra,
            (v.supported_actions || v.safe_actions || []).filter((a) =>
              extra.includes(a),
            ),
          );
        const eligible = eligibleSafeActions(o);
        h += eligible.length
          ? choices(
              "safe_actions",
              groupLabel.safe_action,
              eligible,
              v.safe_actions || [],
            )
          : quiet(
              "Safe 허용 동작을 지정하려면 먼저 이 요소가 지원하는 복구·정비 또는 적재 동작을 선택하세요.",
            );
      }
      if (groups.includes("physical_interface"))
        h += choices(
          "interfaces",
          "설계에 있는 인터페이스",
          C.interfaces,
          v.interfaces || [],
        );
      if (groups.includes("ground_mission_role"))
        h +=
          owner?.kind === "ground"
            ? satellites()
                .map((g) =>
                  select(
                    g.name + " 임무 역할",
                    "v.role_" + g.id,
                    ["unknown", ...C.ground_roles],
                    v["role_" + g.id] || "unknown",
                  ),
                )
                .join("")
            : quiet(
                "소속 자산을 지상국으로 지정하면 위성별 임무 역할을 선택할 수 있습니다.",
              );
      if (groups.includes("ai_model_use"))
        h +=
          select(
            "AI 모델 사용",
            "v.ai",
            ["unknown", "used", "not_used"],
            v.ai || "unknown",
          ) +
          (v.ai === "used"
            ? select(
                "모델 출처",
                "v.model",
                pairs([
                  ...m.nodes.filter(
                    (n) =>
                      shape(n.st) === "store" &&
                      m.edges.some((e) => e.from === n.id && e.to === o.id),
                  ),
                  ...m.edges.filter((e) => e.to === o.id),
                ]),
                v.model,
                "미지정",
              )
            : "");
      if (groups.includes("auth_processor_flow"))
        h += select(
          "인증을 처리하는 명령 흐름",
          "v.auth",
          pairs(m.edges.filter((e) => e.data.includes("command"))),
          v.auth,
          "미지정",
        );
      if (groups.includes("payload_host_relation"))
        h += quiet("위성 소속과 연결한 버스 흐름이 호스트 관계를 나타냅니다.");
      if (groups.includes("operator_relation"))
        h += select(
          "별도 운영 주체",
          "v.operator",
          pairs(m.groups.filter((g) => g.id !== o.asset)),
          v.operator,
          "소속 자산과 동일",
        );
    }
    panel.innerHTML = h;
  }
  // Selectable proof endpoints. EXF is an observation endpoint, not an IMP replacement.
  const goalNames = {
    "IMP-0007": "기존 기능 오용", "IMP-0008": "상태·모드 조작",
    "IMP-0009": "설정 조작", "IMP-0010": "데이터 조작",
    "IMP-0011": "명령·데이터 흐름 조작", "IMP-0012": "소프트웨어·펌웨어·프로그래머블 로직 조작",
    "IMP-0013": "자원 고갈·경합", "IMP-0014": "시각·동기 조작",
    "EXF-0003.02": "하향 자료 포착",
  };
  const goalLabel = (id) => goalNames[id] ? id + " · " + goalNames[id] : id || "미지정";
  const entryUnits = () => m.nodes.filter((n) => shape(n.st) !== "bound" && n.st !== "Free Text Annotation");
  const scopeTargets = () => [...m.groups, ...entryUnits()];
  const goalTargets = () => m.scenario.goal === "EXF-0003.02"
    ? m.groups.filter((g) => g.kind === "sat") : scopeTargets();
  const goalFlows = () => m.edges.filter((e) => e.kind === "downlink" &&
    m.nodes.some((n) => n.id === e.from && n.asset === m.scenario.target));
  function scopePanel() {
    const sc = m.scenario;
    const picker = (key, label, elements) =>
      '<div class="scope-field">' + select(label, "sc." + key, pairs(elements), sc[key], "선택") +
      '<button type="button" class="ctl" data-do="pick-' + key +
      '" aria-label="' + label + ' 캔버스에서 지정" aria-pressed="' + (scopePick === key) + '">' +
      (scopePick === key ? "캔버스에서 선택 중" : "캔버스에서 지정") + '</button></div>';
    return '<div class="panetitle"><h3>시나리오 범위</h3></div><div class="bodypad">' +
      picker("entry", "공격 시작 요소 (Entry)", entryUnits()) +
      quiet("공격자가 처음 접근하는 DFD 요소입니다. 접근 성공은 공격자 가정과 규칙으로 판정합니다.") +
      picker("target", "목표 요소", goalTargets()) +
      select("최종 목표", "sc.goal", Object.keys(goalNames).map((id) => [id, goalLabel(id)]), sc.goal, "미지정") +
      (sc.goal === "EXF-0003.02" ?
        select("포착할 하향 흐름", "sc.goal_flow", pairs(goalFlows()), sc.goal_flow, "선택") +
        select("포착할 데이터", "sc.goal_data",
          (m.edges.find((e) => e.id === sc.goal_flow)?.data || []).filter((k) =>
            ["telemetry", "status_event", "payload_science"].includes(k)), sc.goal_data, "선택") : "") +
      button("page-dfd", "DFD 다시 편집") + '</div>';
  }
  function profileInputs(g, direction = "basic") {
    const sc = m.scenario,
      p = sc.profiles[g.id] || {},
      prefix = "profile." + g.id + ".";
    const tleLine = (n) =>
      '<label class="field">TLE Line ' + n +
      '<textarea class="tle-line" rows="2" spellcheck="false" data-key="' +
      esc(prefix + "line" + n) + '">' + esc(p["line" + n]) + "</textarea></label>";
    const identity =
      g.kind === "sat"
        ? modeField(g) + tleLine(1) + tleLine(2)
        : '<div class="station-coordinates">' +
          input("위도 (°)", prefix + "lat", p.lat, "number", "any") +
          input("경도 (°)", prefix + "lon", p.lon, "number", "any") +
          "</div><details><summary>고급 설정 · 고도와 별도 운용 시간</summary>" +
          input("고도 (m) · 비워두면 0", prefix + "alt", p.alt, "number", "any") +
          select(
            "운용 대상 위성",
            prefix + "mission",
            pairs(satellites()),
            p.mission,
            "미지정",
          ) +
          input(
            "운용 시작 · UTC",
            prefix + "start",
            p.start,
            "datetime-local",
          ) +
          input("운용 종료 · UTC", prefix + "end", p.end, "datetime-local");
    const channel = (key, title, transmit) => {
      const values = p.rf?.[key] || {},
        k = prefix + "rf." + key + ".";
      const numeric = transmit
        ? [
            ["power_w", "송신 전력 (W)"],
            ["antenna_gain_dbi", "안테나 이득 (dBi)"],
            ["bandwidth_hz", "대역폭 (Hz)"],
          ]
        : [
            ["antenna_gain_dbi", "안테나 이득 (dBi)"],
            ["bandwidth_hz", "대역폭 (Hz)"],
            ["noise_figure_db", "잡음 지수 (dB)"],
            ["required_snr_db", "요구 SNR (dB)"],
          ];
      return (
        '<section class="scenario-channel"><h4>' +
        title +
        '</h4><div class="scenario-channel-fields">' +
        numeric
          .map(([n, label]) => input(label, k + n, values[n], "number"))
          .join("") +
        '</div><details><summary>변조·파형 호환성 확인</summary>' +
        input("변조 방식", k + "modulation", values.modulation || "") +
        input("파형", k + "waveform", values.waveform || "") +
        "</details></section>"
      );
    };
    if (direction === "basic")
      return '<details class="asset-profile" data-profile="' + esc(g.id) + '"><summary>' +
        esc(g.name) + '</summary>' + identity + (g.kind === "ground" ?
        quiet("별도 운용 시간을 지정하지 않으면 분석 시간 전체를 사용합니다.") + "</details>" : "") +
        "</details>";
    const channels = direction === "uplink"
      ? (g.kind === "sat" ? channel("uplink_rx", "상향 수신기", false) : channel("uplink_tx", "상향 송신기", true))
      : direction === "downlink"
        ? (g.kind === "sat" ? channel("downlink_tx", "하향 송신기", true) : channel("downlink_rx", "하향 수신기", false))
        : g.kind === "sat" ? '<details><summary>교차링크 프로필</summary>' +
          [["protocol", "프로토콜"], ["frame_class", "프레임 유형"],
            ["auth_domain", "인증 도메인"], ["role", "역할"]]
            .map(([n, label]) => input(label, prefix + "isl." + n, p.isl?.[n])).join("") +
          "</details>" : "";
    return (
      '<div class="scenario-asset-radio" data-radio-profile="' + esc(g.id) + '-' + direction + '"><h4>' +
      esc(g.name) + "</h4>" + channels + "</div>"
    );
  }
  function radioFlowInputs(edge) {
    const first = byId(byId(edge.from)?.asset), second = byId(byId(edge.to)?.asset);
    const title = edge.kind === "uplink" ? "상향링크" : edge.kind === "downlink" ? "하향링크" : "교차링크";
    let content = "";
    if (!first || !second) content = quiet("연결된 자산을 DFD에서 확인하세요.");
    else if (edge.v?.medium === "optical")
      content = quiet("광 지향 계산은 현재 지원하지 않습니다. DFD의 흐름은 유지되지만 ON 접촉 판정에는 사용되지 않습니다.");
    else if (edge.kind === "crosslink")
      content = '<div class="scenario-radio-pair">' + profileInputs(first, "crosslink") +
        profileInputs(second, "crosslink") + '</div>';
    else {
      const ground = first.kind === "ground" ? first : second;
      const sat = first.kind === "sat" ? first : second;
      if (ground.kind !== "ground" || sat.kind !== "sat")
        content = quiet("상향·하향 흐름은 지상국과 위성의 구성요소를 연결해야 합니다.");
      else {
        const direction = edge.kind === "uplink" ? "up" : "down";
        const gp = m.scenario.profiles[ground.id] || {}, sp = m.scenario.profiles[sat.id] || {};
        const name = gp[direction] || sp[direction];
        const hz = m.scenario.frequencies?.[name] || "";
        const tx = edge.kind === "uplink" ? ground : sat;
        const rx = edge.kind === "uplink" ? sat : ground;
        content = input("중심 주파수 (Hz) · 연결된 두 자산에 함께 설정", "flowFrequency." + edge.id, hz, "number") +
          '<div class="scenario-radio-pair">' + profileInputs(tx, edge.kind) +
          profileInputs(rx, edge.kind) + '</div>' +
          quiet("변조·파형을 양쪽 모두 비워두면 설계상 호환된다고 가정합니다. 확인하려면 각 장비의 고급 항목에 입력하세요.");
      }
    }
    return '<details class="scenario-block scenario-flow-profile" data-flow-profile="' + esc(edge.id) + '"><summary>' +
      esc(title + " · " + edge.name) + '<span>' + esc(byId(edge.from)?.name || edge.from) +
      ' → ' + esc(byId(edge.to)?.name || edge.to) + '</span></summary>' + content + '</details>';
  }
  function rfInputsReady(edge) {
    const sc = m.scenario;
    if (!["uplink", "downlink"].includes(edge.kind)) return true;
    const a = byId(byId(edge.from)?.asset), b = byId(byId(edge.to)?.asset);
    const ground = a?.kind === "ground" ? a : b, sat = a?.kind === "sat" ? a : b;
    if (!ground || !sat) return false;
    const dir = edge.kind === "uplink" ? "up" : "down", gp = sc.profiles[ground.id] || {}, sp = sc.profiles[sat.id] || {};
    const tx = edge.kind === "uplink" ? gp.rf?.uplink_tx : sp.rf?.downlink_tx;
    const rx = edge.kind === "uplink" ? sp.rf?.uplink_rx : gp.rf?.downlink_rx;
    const freq = sc.frequencies || {};
    return Number(freq[gp[dir]]) > 0 && Number(freq[sp[dir]]) > 0 &&
      Number(tx?.power_w) > 0 && tx?.antenna_gain_dbi != null &&
      rx?.antenna_gain_dbi != null && Number(rx?.bandwidth_hz) > 0 &&
      rx?.noise_figure_db != null && rx?.required_snr_db != null;
  }
  function scenarioReadiness() {
    const sc = m.scenario;
    const line = (label, status, ok) => '<div class="scenario-ready-row"><strong>' + esc(label) +
      '</strong><span class="' + (ok ? "ready" : "missing") + '">' + esc(status) + '</span></div>';
    let result = line("분석 시간", sc.start && sc.end && sc.start < sc.end ? "입력됨" : "시작·종료 시각 필요", Boolean(sc.start && sc.end && sc.start < sc.end));
    for (const g of m.groups) {
      const p = sc.profiles[g.id] || {};
      if (g.kind === "sat") result += line(g.name + " 궤도", p.line1 && p.line2 ? "TLE 입력됨" : "TLE 두 줄 필요", Boolean(p.line1 && p.line2));
      if (g.kind === "ground") result += line(g.name + " 위치", p.lat !== "" && p.lat != null && p.lon !== "" && p.lon != null ? "위치 입력됨" : "위도·경도 필요", p.lat !== "" && p.lat != null && p.lon !== "" && p.lon != null);
    }
    for (const edge of m.edges.filter(e => ["uplink", "downlink"].includes(e.kind))) {
      const a = byId(byId(edge.from)?.asset), b = byId(byId(edge.to)?.asset);
      const ground = a?.kind === "ground" ? a : b, sat = a?.kind === "sat" ? a : b;
      const role = Boolean(ground && sat && m.nodes.some(n => n.asset === ground.id &&
        n.v?.["role_" + sat.id] && n.v["role_" + sat.id] !== "unknown"));
      result += line(edge.name + " 지상국 임무 역할", role ? "DFD에서 지정됨" : "DFD 지상국 요소에서 지정 필요", role);
      const ready = rfInputsReady(edge);
      result += line(edge.name + " RF", ready ? "계산 입력 준비됨" : "주파수·송수신기 값 중 누락", Boolean(ready));
    }
    return '<div class="scenario-readiness">' + result + '</div>';
  }
  function scenarioView() {
    const sc = m.scenario;
    const linkMode = sc.link_mode || "on";
    const rfFlows = m.edges.filter(e => ["uplink", "downlink", "crosslink"].includes(e.kind));
    const profiles = (kind, heading) => {
      const assets = m.groups.filter(g => g.kind === kind);
      return '<section class="scenario-block"><header><h3>' + heading + '</h3><small>' + assets.length + '개</small></header>' +
        (assets.length ? assets.map(g => profileInputs(g)).join("") :
          quiet("DFD에 등록된 " + (kind === "sat" ? "위성이" : "지상국이") + " 없습니다.")) +
        "</section>";
    };
    const scope = '<section class="scenario-scope-strip"><strong>DFD에서 가져온 범위</strong><span>시작: ' +
      esc(byId(sc.entry)?.name || "미지정") + '</span><span>목표 요소: ' +
      esc(byId(sc.target)?.name || "미지정") + '</span><span>최종 목표: ' +
      esc(goalLabel(sc.goal)) + '</span>' + button("start-scope", "DFD에서 변경") + '</section>';
    const stages = '<div class="scenario-steps" role="group" aria-label="시나리오 입력 단계">' +
      [["basics", "1 시간·위치·궤도"], ["radio", "2 링크별 통신 설정"], ["review", "3 입력 확인"]]
        .map(([step, title]) => '<button type="button" class="ctl scenario-step ' +
          (scenarioStep === step ? "picked" : "") + '" data-do="scenario-step-' + step +
          '" aria-pressed="' + (scenarioStep === step) + '"' + (linkMode === "off" ? " disabled" : "") + '>' + title + '</button>').join("") + '</div>';
    const basic = '<div class="scenario-stage"><section class="scenario-block"><header><h3>분석 시간 · UTC</h3><small>모든 접촉 계산에 적용</small></header><div class="pair">' +
      input("시작 · UTC", "sc.start", sc.start, "datetime-local") +
      input("종료 · UTC", "sc.end", sc.end, "datetime-local") +
      '</div><details><summary>고급 설정 · 샘플 간격</summary>' +
      input("궤도 샘플 간격 (초)", "sc.step", sc.step, "number", 1) +
      quiet("새 프로젝트는 60초로 시작합니다. 짧은 접촉을 더 세밀하게 확인할 때 변경하세요.") +
      '</details></section><div class="scenario-asset-grid">' +
      profiles("sat", "위성 궤도") + profiles("ground", "지상국 위치") +
      '</div><div class="actions scenario-stage-actions">' + button("scenario-step-radio", "링크별 설정 →") + '</div></div>';
    const radio = '<div class="scenario-stage"><p class="note">DFD에 그린 RF 흐름만 표시합니다. 연결된 두 자산의 주파수를 한 번에 설정합니다. 같은 자산의 같은 방향 흐름은 현재 하나의 장비 채널을 공유합니다.</p>' +
      (rfFlows.length ? rfFlows.map(radioFlowInputs).join("") :
        '<section class="scenario-block">' + quiet("DFD에 상향·하향·교차링크가 없습니다.") + '</section>') +
      (rfFlows.some(e => e.kind === "crosslink") ? '<details class="scenario-block"><summary>교차링크 공통 설정</summary>' +
        input("최대 교차링크 거리 (km)", "sc.isl_range", sc.isl_range, "number") +
        select("지구 차폐 검사", "sc.los", ["unknown", "used", "not_used"], sc.los || "unknown") + '</details>' : "") +
      '<details class="scenario-block"><summary>고급 설정 · 기존 주파수 이름과 표</summary>' +
        quiet("기존 프로젝트의 주파수 이름을 확인하거나 여러 링크에 같은 주파수를 지정할 때 사용합니다.") +
        m.groups.map(g => { const p = sc.profiles[g.id] || {}; return '<div class="scenario-frequency-names"><strong>' + esc(g.name) + '</strong>' +
          input("상향 주파수 이름", "profile." + g.id + ".up", p.up || "") +
          input("하향 주파수 이름", "profile." + g.id + ".down", p.down || "") + '</div>'; }).join("") +
        frequencyTable(sc) + '</details><div class="actions scenario-stage-actions">' +
        button("scenario-step-basics", "← 시간·궤도") + button("scenario-step-review", "입력 확인 →") + '</div></div>';
    const extras = '<details class="scenario-block"><summary>공격 경로 관련 가정 · 필요한 경우만</summary>' +
      select("외부 사건", "sc.event", C.scenario_events, sc.event, "없음") +
      (sc.event ? select("사건 대상", "sc.event_target", pairs(scopeTargets()), sc.event_target, "선택") +
        input("사건 가정 설명", "sc.event_basis", sc.event_basis || "") : "") +
      '<details><summary>공개 출처의 자료</summary>' +
        select("자료가 설명하는 자산", "sc.public_subject", pairs(m.groups), sc.public_subject, "미지정") +
        choices("public", "공개된 자료 종류", ["design_config", "spacecraft_descriptors", "known_weaknesses", "command_history"], sc.public || []) +
      '</details></details>';
    const review = '<div class="scenario-stage"><section class="scenario-block"><h3>계산 전 입력 확인</h3>' +
      scenarioReadiness() + quiet("입력 완료는 접촉 성공을 뜻하지 않습니다. 실제 접촉 여부는 계산 결과에서 확인하세요.") +
      '</section>' + extras + '<div class="actions scenario-stage-actions">' +
      button("scenario-step-radio", "← 링크 설정") + button("review-input", "입력 확인") +
      (rfFlows.length ? button("mission-contacts", "접촉 계산") : "") +
      '</div><p class="fb" id="studio-feedback" aria-live="polite"></p></div>';
    return (linkMode === "off" ? '<div class="scenario-off-notice" role="status"><strong>접촉 계산 OFF · 시나리오 입력 잠김</strong><span>DFD에 그린 임무 링크와 공격자 가정으로 분석합니다. ON으로 전환하려면 시스템 DFD의 스위치를 사용하세요.</span></div>' : "") +
      scope + stages + '<fieldset class="scenario-form' + (linkMode === "off" ? ' is-disabled' : '') + '"' +
      (linkMode === "off" ? ' disabled aria-disabled="true"' : '') + '>' +
      (scenarioStep === "basics" ? basic : scenarioStep === "radio" ? radio : review) +
      '</fieldset>' + footer("actor", "공격자 가정 →");
  }
  function resourceCategory(type) {
    if (["credential", "service_right", "supplier_insider"].includes(type)) return "권한";
    if (isPlatform(type) || ["decoy", "emp_asset", "kinetic_asset", "laser_hpm"].includes(type)) return "자산";
    return "장비·도구";
  }
  function resourceTypePicker(label, attr, current, blank) {
    const groups = ["장비·도구", "자산", "권한"].map((category) => {
      const options = C.attacker_resource_types.filter((type) => resourceCategory(type) === category);
      return '<optgroup label="' + category + '">' +
        options.map((type) => option(type, tx(type), current)).join("") + "</optgroup>";
    });
    return '<label class="field">' + label + "<select " + attr + ">" +
      (blank ? option("", "종류 선택", current) : "") + groups.join("") + "</select></label>";
  }
  function resourceForm(x) {
    if (!x) return quiet("목록에서 자원을 선택하거나 새 자원을 추가하세요.");
    let h =
      input("자원 이름", "res.name", x.name) +
      resourceTypePicker("자원 종류", 'data-key="res.type"', x.type);
    if (x.mode === "possible")
      return (
        h +
        select(
          "조달처",
          "res.provider",
          pairs(m.groups.filter(isProvider)),
          x.provider,
          "미지정",
        )
      );
    if (
      [
        "rf_receiver",
        "rf_transmitter",
        "jammer",
        "pnt_spoofer",
        "em_receiver",
      ].includes(x.type)
    )
      h +=
        select(
          "대상 데이터 흐름 · 선택만으로 접촉은 성립하지 않음",
          "res.flow",
          pairs(
            m.edges.filter((f) =>
              [
                "uplink",
                "downlink",
                "crosslink",
                "environment_signal",
              ].includes(f.kind),
            ),
          ),
          x.flow,
          "미지정",
        ) +
        select(
          "장비 대역",
          "res.band",
          ["unknown", "vhf", "uhf", "s", "l", "x", "ka"],
          x.band || "unknown",
        );
    if ((m.scenario.link_mode || "on") === "off" && ["rf_receiver", "rf_transmitter"].includes(x.type))
      h += select("이 장비의 프레임 접촉 가정", "res.contact",
        [["unknown", "가정하지 않음"], ["assumed", x.type === "rf_receiver" ?
          (m.edges.find(f => f.id === x.flow)?.kind === "downlink" ? "선택한 하향링크의 프레임 수신 가능" : "선택한 상향링크의 프레임 관측 가능") :
          "선택한 상향링크 수신기로 프레임 송신 가능"]],
        x.contact || "unknown") + quiet("OFF 모드의 분석 가정입니다. 실제 RF 접촉이나 명령 수락을 계산·확인한 결과는 아닙니다.");
    if (x.type === "credential")
      h +=
        select(
          "대상 서비스",
          "res.service",
          pairs(m.nodes.filter(isService)),
          x.service,
          "미지정",
        ) +
        select(
          "자격 범위",
          "res.scope",
          credentialUses,
          x.scope,
          "미지정",
        );
    if (x.type === "credential" && x.scope === "login") {
      const targets = groundSessionTargets(x, m);
      if (targets.length || x.sessionTarget)
        h += select("이 로그인으로 접속 가능한 지상 관리망", "res.sessionTarget", pairs(targets),
          x.sessionTarget, "미지정");
    }
    if (x.type === "service_right")
      h +=
        select(
          "서비스 제공자",
          "res.provider",
          pairs(m.groups.filter(isProvider)),
          x.provider,
          "미지정",
        ) +
        select(
          "이용 범위",
          "res.scope",
          serviceUses,
          x.scope,
          "미지정",
        );
    if (x.type === "supplier_insider")
      h += select("접근 가능한 공급업체", "res.provider",
        pairs(m.groups.filter(g => g.kind === "supplier")), x.provider, "미지정") +
        choices("modules", "발사 전에 수정 가능한 위성 소프트웨어 모듈",
          m.nodes.filter(n => m.groups.some(g => g.id === n.asset && g.kind === "sat") &&
            [...(fixedRoles[n.st] || []), ...(n.v.roles || [])].includes("software_module")).map(n => n.id),
          x.modules || (x.module ? [x.module] : []));
    if (["exploit_tool", "maintenance_tool"].includes(x.type))
      h += select(
        "대상 역할",
        "res.role",
        [...new Set(Object.values(C.roles_by_stencil).flat())].sort(),
        x.role,
        "미지정",
      );
    if (isPlatform(x.type))
      h += select(
        "통제하는 위성", "res.assetRef", pairs(satellites()), x.assetRef, "DFD 외부의 독립 자산",
      ) + choices(
        "mount",
        "탑재 장비",
        m.resources
          .filter(isMountable)
          .map((y) => y.id),
        x.mount || [],
      );
    return h;
  }
  function currentResource() {
    return m.resources.find(
      (x) => x.id === m.resource && x.mode === m.resourceMode,
    );
  }
  function download(name, text) {
    const url = URL.createObjectURL(
      new Blob([text], { type: "text/plain;charset=utf-8" }),
    );
    const a = document.createElement("a");
    a.href = url;
    a.download = name;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  function checkModel(v) {
    const arrays = ["groups", "nodes", "edges", "resources"];
    if (
      !v ||
      !arrays.every((k) => Array.isArray(v[k])) ||
      !v.groups.length ||
      !v.scenario?.modes ||
      !v.scenario?.profiles
    )
      throw Error("SatVAL v2 모델 구조를 확인하세요.");
    if (v.scenario.link_mode === undefined) v.scenario.link_mode = "on";
    if (!["on", "off"].includes(v.scenario.link_mode))
      throw Error("링크 판정 모드는 ON 또는 OFF여야 합니다.");
    const all = arrays.flatMap((k) => v[k]),
      ids = new Set();
    for (const x of all) {
      if (
        !x ||
        typeof x.id !== "string" ||
        [
          "constructor",
          "prototype",
          "toString",
          "valueOf",
          "hasOwnProperty",
        ].includes(x.id) ||
        !/^([a-z][A-Za-z0-9_]*)$/.test(x.id) ||
        ids.has(x.id) ||
        typeof x.name !== "string"
      )
        throw Error("요소 ID 또는 이름을 확인하세요.");
      ids.add(x.id);
    }
    const groupIds = new Set(v.groups.map((g) => g.id)),
      nodeIds = new Set(v.nodes.map((n) => n.id));
    const tuple = (a, length) =>
      Array.isArray(a) && a.length === length && a.every(Number.isFinite);
    for (const g of v.groups)
      if (
        g.layout &&
        (!tuple(g.layout, 4) || g.layout[2] <= 0 || g.layout[3] <= 0)
      )
        throw Error("자산 영역의 위치와 크기를 확인하세요.");
    if (
      v.viewport &&
      (!Number.isFinite(v.viewport.x) ||
        !Number.isFinite(v.viewport.y) ||
        !Number.isFinite(v.viewport.zoom) ||
        v.viewport.zoom <= 0)
    )
      throw Error("캔버스의 위치와 확대 비율을 확인하세요.");
    for (const n of v.nodes)
      if (
        !meta.has(n.st) ||
        !groupIds.has(n.asset) ||
        !Number.isFinite(n.x) ||
        !Number.isFinite(n.y) ||
        (n.size && (!tuple(n.size, 2) || n.size.some((value) => value <= 0))) ||
        !n.v
      )
        throw Error("DFD 요소의 소속 또는 유형이 유효하지 않습니다.");
    for (const e of v.edges)
      if (
        !meta.has(e.st) ||
        !nodeIds.has(e.from) ||
        !nodeIds.has(e.to) ||
        !Array.isArray(e.data) ||
        (e.route_offset &&
          (!Number.isFinite(e.route_offset.x) ||
            !Number.isFinite(e.route_offset.y))) ||
        !e.v ||
        (e.v.commandRoutes !== undefined &&
          (!Array.isArray(e.v.commandRoutes) || !e.v.commandRoutes.every(path =>
            Array.isArray(path) && path.length && path.every(id => typeof id === "string"))))
      )
        throw Error("DFD 흐름의 단말을 확인하세요.");
    if (!["dfd", "scenario", "actor", "result"].includes(v.page))
      v.page = "dfd";
    if (!ids.has(v.selected)) v.selected = v.nodes[0]?.id || v.groups[0].id;
    if (!["held", "possible"].includes(v.resourceMode)) v.resourceMode = "held";
    if (!v.resources.some((r) => r.id === v.resource && r.mode === v.resourceMode))
      v.resource = v.resources.find((r) => r.mode === v.resourceMode)?.id || "";
  }
  async function openProject(inputEl) {
    try {
      const f = inputEl.files?.[0];
      if (!f) return;
      if (f.size > 3_000_000)
        throw Error("프로젝트 크기는 3 MB 이하여야 합니다.");
      const file = JSON.parse(await f.text());
      if (file.format !== "satval-v2")
        throw Error("v2 프로젝트 파일을 선택하세요.");
      checkModel(file.model);
      history.replaceState({}, "", location.pathname);
      draftKey = "satval.v2.project";
      draftStorage = localStorage;
      activeSavedId = null;
      root.querySelector(".mast small").textContent = f.name.replace(/\.json$/i, "");
      root.querySelector(".project-open-menu").open = false;
      closeCanvas();
      scopePick = "";
      m = file.model;
      selectedIds = new Set(m.selected ? [m.selected] : []);
      resetUndo();
      template = "";
      pending = null;
      report = null;
      store();
      draw();
    } catch (e) {
      window.alert(e.message);
    } finally {
      inputEl.value = "";
    }
  }
  const saveDialog = root.querySelector("#project-save-dialog");
  saveDialog.addEventListener("close", () => {
    if (saveDialog.returnValue !== "save") return;
    const name = root.querySelector("#project-save-name").value.trim();
    if (!name) return;
    const rows = savedProjects();
    const identifier = activeSavedId || crypto.randomUUID();
    const row = { id: identifier, name, modified: Date.now(), model: structuredClone(m) };
    const index = rows.findIndex(item => item.id === identifier);
    if (index < 0) rows.push(row);
    else rows[index] = row;
    try {
      localStorage.setItem(savedProjectsKey, JSON.stringify(rows));
    } catch {
      window.alert("브라우저 저장 공간이 부족합니다. 내보내기에서 프로젝트 JSON을 저장하세요.");
      return;
    }
    activeSavedId = identifier;
    draftKey = "satval.v2.savedDraft." + identifier;
    draftStorage = sessionStorage;
    history.replaceState({}, "", "?saved=" + encodeURIComponent(identifier));
    root.querySelector(".mast small").textContent = name;
    fillSavedProjectMenu(root);
    root.querySelector(".project-open-menu").open = false;
  });
  function missionContactsPanel(rows) {
    if (!rows?.length) return "";
    const dfdOnly = (m.scenario.link_mode || "on") === "off";
    const reasons = {
      missing_orbit_profile: "궤도 프로필 미입력",
      missing_station_or_satellite_orbit_profile: "지상국 또는 위성 프로필 미입력",
      station_mission_role_missing: "지상국 임무 역할 미지정",
      no_station_operation_window: "지상국 운용 시간 미지정",
      optical_pointing_model_not_available: "광 지향 계산 미지원",
    };
    const utc = (value) => new Date(value).toISOString().slice(0, 19).replace("T", " ");
    const start = dfdOnly ? 0 : Date.parse(m.scenario.start.replace(/Z$/, "") + "Z");
    const end = dfdOnly ? 0 : Date.parse(m.scenario.end.replace(/Z$/, "") + "Z");
    const items = rows.map((row) => {
      const flow = byId(row.flow);
      if (!flow) return "";
      const rfMissing = !dfdOnly && !row.reason && !row.signal_count && !rfInputsReady(flow);
      const verdict = dfdOnly ? "DFD 선으로 사용" : row.reason ? "미계산" : rfMissing ? "RF 입력 부족 · 미검증" : row.frame_count ? "프레임 접촉 확인" : row.signal_count ? "신호만 확인" : "접촉 샘플 없음";
      const label = row.frame_count ? "프레임" : "신호";
      const spans = row.windows.map(([a, b]) => {
        const left = 100 * (Date.parse(a) - start) / (end - start);
        const width = 100 * (Date.parse(b) - Date.parse(a)) / (end - start);
        return '<i style="left:' + left + '%;width:' + width + '%"></i>';
      }).join("");
      const periods = row.windows.map(([a, b]) => {
        const first = utc(a), last = utc(b);
        return "<li>" + first + (first === last ? "" : " ~ " + (first.slice(0,10) === last.slice(0,10) ? last.slice(11) : last)) + "</li>";
      }).join("");
      return '<div class="mission-contact" data-contact-flow="' + esc(row.flow) + '"><header><strong>' +
        esc(flow.name) + '</strong><span>' + esc(verdict) + '</span></header><p>' +
        esc(byId(flow.from)?.name) + " → " + esc(byId(flow.to)?.name) + ' <button type="button" class="ctl" data-view-flow="' +
        esc(flow.id) + '">DFD에서 보기</button></p>' +
        (dfdOnly ? quiet("실제 접촉 시각과 프레임 수신은 계산하지 않았습니다.") : row.reason ? quiet(reasons[row.reason] || row.reason) : rfMissing ? quiet("송신·수신기의 필수 RF 값이 빠져 접촉 여부를 판정할 수 없습니다.") :
          '<div class="contact-track" aria-hidden="true">' + spans + '</div><small>신호 ' +
          row.signal_count + '개 · 프레임 ' + row.frame_count + '개 샘플</small>') +
        (periods ? '<details><summary>' + label + ' 접촉 구간 ' + row.windows.length +
          '개 · UTC</summary><ul>' + periods + '</ul></details>' : "") + '</div>';
    }).join("");
    return '<section class="mission-contacts"><h3>임무 링크</h3>' +
      quiet(dfdOnly ? "OFF · DFD의 링크 선만 사용합니다. 공격자 장비의 접촉은 별도입니다." : utc(start) + " ~ " + utc(end) + " UTC · " + m.scenario.step +
        "초 간격. 각 구간은 접촉이 확인된 첫 샘플과 마지막 샘플 사이입니다.") + items + '</section>';
  }
  function resultView() {
    const goal = m.scenario.goal,
      target = byId(m.scenario.target)?.name || "미지정";
    const graph = report?.graph;
    let h =
      '<div class="analysis-toolbar"><dl class="proof-scope"><div><dt>공격 시작 요소</dt><dd>' +
      esc(byId(m.scenario.entry)?.name || "미지정") +
      '</dd></div><div><dt>목표 요소</dt><dd>' + esc(target) +
      '</dd></div><div><dt>최종 목표</dt><dd>' + esc(goalLabel(goal)) +
      '</dd></div></dl><div class="actions">' +
      '<button type="button" class="ctl" data-do="static" ' +
      (busy ? "disabled" : "") +
      '>static.P 다운로드</button><button type="button" class="mainbtn" data-do="run" ' +
      (busy ? "disabled" : "") +
      ">" +
      (busy ? "계산 중…" : "그래프 계산") +
      "</button></div></div>";
    if (runFault) h += '<p class="note" role="alert">' + esc(runFault) + "</p>";
    if (busy) h += quiet("현재 모델의 입력을 생성하고 있습니다.");
    if (graph?.reachable)
      h += '<div class="proof-root"></div>';
    else if (graph)
      h +=
        '<p class="proof-verdict" data-goal-reached="false"><strong>목표 미도달</strong><span>현재 static.P로 계산한 결과, 선택한 목표를 도출하는 근거가 없습니다.</span></p>';
    else if (!busy && !runFault)
      h += quiet(!goal ? "미계산 · 계산용 최종 목표가 미지정 상태입니다. 시나리오 탭에서 목표를 선택하세요." :
        "그래프 계산을 누르면 현재 모델로 MulVAL을 실행합니다.");
    if (report) {
      h += missionContactsPanel(report.mission_contacts);
      h +=
        '<p class="quiet">시작 사실 ' +
        report.fact_count +
        "개" +
        (graph
          ? " · MulVAL 노드 " +
            graph.nodes.length +
            "개 · 연결 " +
            graph.edges.length +
            "개"
          : "") +
        "</p>";
      if (report.notes.length)
        h +=
          "<details open><summary>계산 범위</summary>" +
          report.notes.map((n) => quiet(n)).join("") +
          "</details>";
      h +=
        "<details><summary>실행 입력 static.P</summary><pre>" +
        esc(report.static) +
        "</pre></details>";
    }
    return (
      '<div class="analysis-result" aria-live="polite">' +
      h +
      "</div>" +
      footer("dfd", "DFD로 돌아가기")
    );
  }
  async function evaluateInput(action) {
    if (busy) return;
    const analyze = action === "analyze";
    const key = modelKey();
    let payload;
    try {
      const err = errors();
      if (err.length) throw Error(err.join(" "));
      payload = compileModel(m, meta);
    } catch (e) {
      runFault = e.message;
      report = null;
      draw();
      return;
    }
    busy = true;
    runFault = "";
    if (analyze) report = null;
    draw();
    try {
      const res = await fetch("/api/v2/" + (analyze ? "analyze" : "static"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (!res.ok)
        throw Error(
          typeof data.detail === "string"
            ? data.detail
            : "입력 형식을 확인하세요.",
        );
      if (key !== modelKey()) return;
      if (analyze || !report || data.sha256 !== report.sha256) report = data;
      if (action === "download") download("static.P", data.static);
    } catch (e) {
      if (key === modelKey()) runFault = e.message;
    } finally {
      busy = false;
      draw();
    }
  }
  const runAnalysis = () => evaluateInput("analyze"),
    exportStatic = () => evaluateInput("download");
  function actorView() {
    const rows = m.resources.filter((x) => x.mode === m.resourceMode);
    const item = currentResource();
    const issue = item && assumptionIssue(item, m);
    return (
      '<div class="two actor-layout"><section class="scenario-block"><h3>자원 목록</h3><div class="actions">' +
      ["held", "possible"]
        .map(
          (k) =>
            '<button type="button" data-do="resmode-' +
            k +
            '" aria-pressed="' + (m.resourceMode === k) + '" class="ctl ' +
            (m.resourceMode === k ? "picked" : "") +
            '">' +
            (k === "held" ? "초기 보유·통제" : "조달 가능") + " · " +
            m.resources.filter((r) => r.mode === k).length +
            "</button>",
        )
        .join("") +
      "</div>" +
      quiet(m.resourceMode === "held"
        ? "시나리오가 시작될 때 이미 가진 장비, 통제하는 자산, 사용할 수 있는 권한을 등록하세요."
        : "나중에 확보할 수 있는 자원과 조달처를 등록하세요.") +
      '<div class="resource-add">' +
      resourceTypePicker("추가할 자원 종류", 'id="new-resource-type"', "", true) +
      '<button type="button" class="ctl" data-do="res-add" disabled>추가</button></div>' +
      (rows.length
        ? rows
            .map(
              (x) =>
                '<button type="button" class="ctl resitem ' +
                (x.id === m.resource ? "picked" : "") +
                '" data-rid="' +
                esc(x.id) +
                '"><strong>' +
                esc(x.name) +
                "</strong><small>" +
                esc(resourceCategory(x.type) + " · " + tx(x.type)) +
                "</small></button>",
            )
            .join("")
        : quiet("등록한 자원 없음")) +
      '</section><section class="scenario-block"><h3>선택한 자원 속성</h3>' +
      resourceForm(item) +
      (issue ? '<p class="note" role="status">' + esc(issue) + "</p>" : "") +
      (item ? button("res-delete", "자원 삭제") : "") +
      "</section></div>" +
      footer("result", "공격 그래프 →")
    );
  }
  function frequencyTable(sc) {
    return (
      "<h3>공통 주파수표</h3>" +
      Object.entries(sc.frequencies || {})
        .map(
          ([name, hz]) =>
            '<div class="reviewrow"><span>' +
            esc(name) +
            " · " +
            esc(hz) +
            ' Hz</span><button type="button" class="ctl" data-remove-freq="' +
            esc(name) +
            '">삭제</button></div>',
        )
        .join("") +
      input("주파수 이름", "sc.freq_name", sc.freq_name) +
      input("주파수 (Hz)", "sc.freq_hz", sc.freq_hz, "number") +
      button("add-frequency", "주파수 등록")
    );
  }
  function errors() {
    const sc = m.scenario,
      err = [];
    if ((sc.link_mode || "on") === "on" && (!sc.start || !sc.end || sc.start >= sc.end))
      err.push("종료 시각을 시작 시각 뒤로 설정하세요.");
    const orbitConfigured = satellites().some(g => sc.profiles[g.id]?.line1 || sc.profiles[g.id]?.line2);
    const stepEntered = sc.step != null && sc.step !== "";
    if ((sc.link_mode || "on") === "on" && (orbitConfigured || stepEntered) && (!Number.isInteger(Number(sc.step)) || Number(sc.step) < 1))
      err.push("샘플 간격에 1초 이상의 정수를 입력하세요.");
    if (!entryUnits().some((n) => n.id === sc.entry) || !goalTargets().some((n) => n.id === sc.target))
      err.push("DFD에서 시작 요소와 목표 요소를 선택하세요.");
    if (!Object.hasOwn(goalNames, sc.goal))
      err.push("DFD의 시나리오 범위에서 계산용 최종 목표를 선택하세요.");
    if (sc.event && !scopeTargets().some((n) => n.id === sc.event_target))
      err.push("외부 사건이 발생하는 대상을 선택하세요.");
    if ((sc.link_mode || "on") === "off" && sc.event && !sc.event_basis)
      err.push("OFF에서 사건을 가정하려면 사건 가정 설명을 입력하세요.");
    if (sc.goal === "EXF-0003.02" &&
        (!goalFlows().some((e) => e.id === sc.goal_flow) ||
         !["telemetry", "status_event", "payload_science"].includes(sc.goal_data) ||
         !m.edges.find((e) => e.id === sc.goal_flow)?.data.includes(sc.goal_data)))
      err.push("EXF 목표에는 대상 위성의 하향 흐름과 포착할 데이터 종류를 선택하세요.");
    if ((sc.link_mode || "on") === "on" && sc.public?.length && !m.groups.some((g) => g.id === sc.public_subject))
      err.push("공개 자료가 설명하는 자산을 선택하세요.");
    for (const g of m.groups) {
      const p = sc.profiles[g.id] || {};
      if (
        (sc.link_mode || "on") === "on" && g.kind === "ground" &&
        (p.start || p.end) &&
        (!p.start || !p.end || p.end <= p.start)
      )
        err.push(g.name + " 운용 구간을 확인하세요.");
    }
    return err;
  }
  function renderActive(keep = true) {
    const detailKey = (d) => {
      const profile = d.closest("[data-profile]");
      const flow = d.closest("[data-flow-profile]");
      const title = d.querySelector(":scope > summary")?.textContent.split(" · ")[0];
      return JSON.stringify([profile?.dataset.profile, flow?.dataset.flowProfile, d === profile || d === flow ? "" : title]);
    };
    const opened = new Set(keep
      ? [...body.querySelectorAll("details[open]")].map(detailKey)
      : []);
    const scroll = body.querySelector(".props")?.scrollTop || 0;
    draw();
    for (const d of body.querySelectorAll("details"))
      if (opened.has(detailKey(d))) d.open = true;
    const panel = body.querySelector(".props");
    if (panel) panel.scrollTop = keep ? scroll : 0;
  }
  function chooseObject(id) {
    if (scopePick) {
      if (!id) return;
      const eligible = scopePick === "entry" ? entryUnits() : goalTargets();
      if (!eligible.some((n) => n.id === id)) {
        notice = scopePick === "entry" ? "Entry는 프로세스, 저장소, 외부 주체에서 선택하세요." : "목표는 자산 또는 구성요소에서 선택하세요.";
        paint();
        return;
      }
      m.scenario[scopePick] = id;
      notice = scopePick === "entry"
        ? "시작 요소를 지정했습니다. 이제 목표 요소를 선택하세요."
        : "목표 요소로 지정했습니다. 최종 목표를 확인하고 시나리오로 진행하세요.";
      scopePick = "target";
      draw();
      store();
      return;
    }
    selectedIds = new Set(id ? [id] : []);
    const o = byId(id);
    if (!o) {
      if (id !== null || pending || template) return;
      m.selected = null;
      inspector();
      paint();
      store();
      return;
    }
    if (
      pending &&
      template &&
      shape(template) === "flow" &&
      (!m.nodes.includes(o) ||
        shape(o.st) === "bound" ||
        o.st === "Free Text Annotation")
    ) {
      notice = "연결할 프로세스·저장소·외부 주체를 선택하세요.";
      paint();
      return;
    }
    if (
      pending &&
      template &&
      shape(template) === "flow" &&
      m.nodes.includes(o)
    ) {
      if (!pending.from) {
        pending.from = id;
        notice = "도착 요소를 선택하세요.";
        paint();
        return;
      }
      if (pending.from === id) {
        notice = "다른 도착 요소를 선택하세요.";
        paint();
        return;
      }
      id = addFlow(pending.from, id, draft);
    } else if (
      pending?.placing &&
      shape(template) !== "flow" &&
      m.groups.includes(o)
    ) {
      putNode(o, ...origin(o));
      return;
    }
    const sameSelection = !template && m.selected === id;
    m.selected = id;
    selectedIds = new Set(id ? [id] : []);
    template = "";
    draft = null;
    pending = null;
    notice = "";
    renderActive(sameSelection);
    store();
  }
  function toggleSelection(id) {
    if (selectedIds.has(id)) selectedIds.delete(id);
    else selectedIds.add(id);
    m.selected = selectedIds.has(id) ? id : [...selectedIds].at(-1) || null;
    template = "";
    draft = null;
    pending = null;
    notice = "";
    draw();
    store(false);
  }
  function undo() {
    if (undoStates.length < 2) return;
    undoStates.pop();
    const page = m.page;
    m = structuredClone(undoStates.at(-1));
    m.page = page;
    m.selected = null;
    selectedIds.clear();
    undoKey = undoContentKey();
    template = "";
    draft = null;
    pending = null;
    closeCanvas();
    draw();
    store(false);
  }
  function deleteSelected() {
    if (m.page !== "dfd" || scopePick) return;
    const ids = new Set(selectedIds.size ? selectedIds : m.selected ? [m.selected] : []);
    if (!ids.size) return;
    const groups = new Set(m.groups.filter(g => ids.has(g.id)).map(g => g.id));
    const nodes = new Set(m.nodes.filter(n => ids.has(n.id) || groups.has(n.asset)).map(n => n.id));
    const flows = new Set(m.edges.filter(e => ids.has(e.id) || nodes.has(e.from) || nodes.has(e.to)).map(e => e.id));
    const removed = new Set([...groups, ...nodes, ...flows]);
    m.groups = m.groups.filter(g => !groups.has(g.id));
    m.nodes = m.nodes.filter(n => !nodes.has(n.id));
    m.edges = m.edges.filter(e => !flows.has(e.id));
    for (const group of groups) {
      delete m.scenario.modes[group];
      delete m.scenario.profiles[group];
    }
    for (const key of ["entry", "target", "event_target", "public_subject", "goal_flow"])
      if (removed.has(m.scenario[key])) m.scenario[key] = "";
    if (!m.scenario.goal_flow) m.scenario.goal_data = "";
    for (const node of m.nodes) {
      if (node.v.stock) node.v.stock = node.v.stock.filter(row => !groups.has(row.subject));
      for (const row of node.v.stock || []) if (flows.has(row.origin)) row.origin = "";
    }
    for (const edge of m.edges)
      if (edge.v.commandRoutes) edge.v.commandRoutes = edge.v.commandRoutes
        .map(route => route.filter(id => !flows.has(id))).filter(route => route.length);
    for (const resource of m.resources) {
      for (const key of ["flow", "service", "sessionTarget", "provider", "assetRef", "module", "subject", "location"])
        if (removed.has(resource[key])) delete resource[key];
      if (resource.mount) resource.mount = resource.mount.filter(id => !removed.has(id));
      if (resource.modules) resource.modules = resource.modules.filter(id => !removed.has(id));
    }
    m.selected = null;
    selectedIds.clear();
    template = "";
    draft = null;
    pending = null;
    closeCanvas();
    draw();
    store();
  }
  function globalId(prefix) {
    return id(prefix);
  }
  function pickTemplate(st) {
    if (!meta.has(st)) return;
    if (!m.groups.length) {
      notice = "먼저 + 위성 또는 + 지상국으로 영역을 추가하세요.";
      paint();
      return;
    }
    selectedIds.clear();
    m.selected = null;
    template = st;
    draft = newDraft(st);
    pending = { placing: true };
    notice = shape(st) === "flow" ? "출발 요소를 선택하세요." : "캔버스에서 배치할 위치를 선택하세요.";
    for (const button of root.querySelectorAll("#studio-list [data-st]"))
      button.setAttribute("aria-pressed", String(button.dataset.st === st));
    inspector();
    paint();
    root.querySelector(".props").scrollTop = 0;
  }
  function autoPosition(group) {
    const [left, top, width, height] = zone(group);
    const count = m.nodes.filter(n => n.asset === group.id).length;
    const columns = Math.max(1, Math.floor((width - 30) / 78));
    return [
      Math.min(left + width - 32, left + 45 + (count % columns) * 78),
      Math.min(top + height - 32, top + 65 + Math.floor(count / columns) * 70),
    ];
  }
  function putNode(group, x, y) {
    if (!draft || shape(draft.st) === "flow") return;
    const n = {
      ...structuredClone(draft),
      id: globalId("unit"),
      asset: group.id,
      x,
      y,
    };
    m.nodes.push(n);
    pending = null;
    chooseObject(n.id);
  }
  function setField(key, value) {
    const [parent, part, sub] = key.split(".");
    if (parent === "flowFrequency") {
      const edge = m.edges.find(e => e.id === part && ["uplink", "downlink"].includes(e.kind));
      if (!edge) return;
      const ownerIds = new Set([byId(edge.from)?.asset, byId(edge.to)?.asset].filter(Boolean));
      let expanded = true;
      while (expanded) {
        expanded = false;
        for (const related of m.edges.filter(e => e.kind === edge.kind)) {
          const ends = [byId(related.from)?.asset, byId(related.to)?.asset].filter(Boolean);
          if (ends.some(id => ownerIds.has(id))) for (const id of ends)
            if (!ownerIds.has(id)) { ownerIds.add(id); expanded = true; }
        }
      }
      const dir = edge.kind === "uplink" ? "up" : "down";
      const name = "freq_" + edge.id;
      m.scenario.frequencies ||= {};
      if (value === "") delete m.scenario.frequencies[name];
      else if (Number(value) > 0) m.scenario.frequencies[name] = Number(value);
      for (const owner of ownerIds) {
        const p = (m.scenario.profiles[owner] ||= {});
        p[dir] = value === "" ? "" : name;
      }
      return;
    }
    if (parent === "sc") {
      m.scenario[part] = value;
      if (scopePick) {
        notice = "";
        if (part === "entry" && value) scopePick = "target";
      }
      return;
    }
    if (parent === "mode") {
      if (value) m.scenario.modes[part] = value;
      else delete m.scenario.modes[part];
      return;
    }
    if (parent === "profile") {
      const p = (m.scenario.profiles[part] ||= {});
      if (sub === "rf") {
        const [, , , channel, field] = key.split(".");
        const cfg = ((p.rf ||= {})[channel] ||= {});
        if (value === "") delete cfg[field];
        else
          cfg[field] = ["modulation", "waveform"].includes(field)
            ? value
            : Number(value);
      } else if (sub === "isl") {
        const cfg = (p.isl ||= {});
        const name = key.split(".")[3];
        if (value) cfg[name] = value;
        else delete cfg[name];
      } else p[sub] = value;
      return;
    }
    if (parent === "res") {
      const x = currentResource();
      if (x) {
        if (["type", "service", "scope"].includes(part) && x[part] !== value)
          delete x.sessionTarget;
        if (["type", "flow"].includes(part) && x[part] !== value)
          delete x.contact;
        if (part === "type" && x.type !== value) {
          for (const key of [
            "flow",
            "contact",
            "scope",
            "service",
            "band",
            "role",
            "mount",
            "provider",
            "assetRef",
            "module",
            "modules",
            "subject",
            "knowledge",
          ])
            delete x[key];
        }
        x[part] = value;
        if (part === "type" && !isMountable(x))
          for (const r of m.resources)
            if (r.mount) r.mount = r.mount.filter((id) => id !== x.id);
      }
      return;
    }
    const o = editObj();
    if (!o) return;
    if (parent === "cmdRoute") {
      const routes = [...(o.v.commandRoutes || [])];
      const path = (routes[Number(part)] || []).slice(0, Number(sub));
      if (value) path.push(value);
      if (path.length) routes[Number(part)] = path;
      else routes.splice(Number(part), 1);
      if (routes.length) o.v.commandRoutes = routes;
      else delete o.v.commandRoutes;
      return;
    }
    if (parent === "groupKind") {
      o.kind = value;
      return;
    }
    if (parent === "stock") {
      o.v.stock[Number(part)][sub] = value;
      if (sub === "kind") o.v.stock[Number(part)].origin = "";
      return;
    }
    if (parent === "v") {
      o.v[part] = value;
      return;
    }
    if (parent === "asset" && o.asset !== value && !template) {
      const g = byId(value);
      if (g) [o.x, o.y] = origin(g);
    }
    if (parent === "kind") {
      o.st = flowTypes[value];
      o.kindEdited = true;
      if (template) template = o.st;
    }
    o[key] = value;
  }
  function setList(key, value, checked) {
    const o = editObj();
    const target =
      key === "public"
        ? m.scenario
        : key === "mount"
          ? currentResource()
          : key === "modules"
            ? currentResource()
          : key === "knowledge"
            ? currentResource()
          : key === "data"
            ? o
            : o.v;
    if (key === "supported_actions" && !target[key])
      target[key] = (target.safe_actions || []).filter((a) =>
        supportedSafeActions(o).includes(a),
      );
    target[key] = checked
      ? [...new Set([...(target[key] || []), value])]
      : (target[key] || []).filter((x) => x !== value);
    if (
      ["functions", "supported_actions", "roles"].includes(key) &&
      target.safe_actions
    )
      target.safe_actions = target.safe_actions.filter((x) =>
        eligibleSafeActions(o).includes(x),
      );
  }
  root.addEventListener("input", (e) => {
    const t = e.target;
    if (t.id === "studio-search") {
      search = t.value;
      searchCollapsed.clear();
      shelf();
      return;
    }
    if (t.matches("input[data-key], textarea[data-key]")) {
      setField(t.dataset.key, t.value);
      if (m.page === "scenario" || m.page === "actor") store(false);
      if (m.page === "dfd" && t.dataset.key === "name" && !template) paint();
    }
  });
  root.addEventListener("change", (e) => {
    const t = e.target;
    if (t.id === "new-resource-type") {
      root.querySelector('[data-do="res-add"]').disabled = !t.value;
      return;
    }
    if (t.id === "project-open") {
      void openProject(t);
      return;
    }
    if (t.hasAttribute("data-list"))
      setList(t.dataset.list, t.value, t.checked);
    else if (t.hasAttribute("data-key")) setField(t.dataset.key, t.value);
    else return;
    if (t.tagName === "SELECT" || t.type === "checkbox") renderActive();
    else if (m.page === "dfd" && t.name === "satellite-start-mode") paint();
    else if (m.page === "actor" && t.dataset.key === "res.name") {
      const b = root.querySelector('[data-rid="' + m.resource + '"] strong');
      if (b) b.textContent = t.value;
    }
    store();
  });
  function switchMode(mode) {
    m.resourceMode = mode;
    m.resource = m.resources.find((r) => r.mode === mode)?.id || "";
  }
  function action(cmd) {
    if (cmd.startsWith("scenario-step-")) {
      scenarioStep = cmd.slice("scenario-step-".length);
      renderActive();
      return;
    }
    if (cmd === "delete-selection") {
      deleteSelected();
      return;
    }
    if (cmd === "new-project") {
      location.href = "?new=" + encodeURIComponent(crypto.randomUUID());
      return;
    }
    if (cmd === "toggle-link-mode") {
      m.scenario.link_mode = (m.scenario.link_mode || "on") === "on" ? "off" : "on";
      renderActive();
      store();
      return;
    }
    if (cmd === "start-scope" || cmd === "pick-entry" || cmd === "pick-target") {
      changePage("dfd", cmd === "pick-target" ? "target" : "entry");
      return;
    }
    if (cmd === "owner-properties") {
      if (selected()?.asset) chooseObject(selected().asset);
      return;
    }
    if (cmd === "add-frequency") {
      const sc = m.scenario,
        name = (sc.freq_name || "").trim(),
        hz = Number(sc.freq_hz);
      if (
        !/^[A-Za-z][A-Za-z0-9_]*$/.test(name) ||
        !(hz > 0 && Number.isFinite(hz))
      ) {
        window.alert(
          "영문으로 시작하는 주파수 이름과 양수 Hz 값을 입력하세요.",
        );
        return;
      }
      (sc.frequencies ||= {})[name] = hz;
      sc.freq_name = "";
      sc.freq_hz = "";
      renderActive();
      store();
      return;
    }
    if (cmd.startsWith("page-")) {
      changePage(cmd.slice(5));
      return;
    }
    if (cmd === "mission-contacts") {
      changePage("result");
      void evaluateInput("contacts");
      return;
    }
    if (cmd === "run") {
      void runAnalysis();
      return;
    }
    if (cmd === "static") {
      void exportStatic();
      return;
    }
    if (cmd === "save-project") {
      const current = savedProjects().find(row => row.id === activeSavedId);
      root.querySelector("#project-save-name").value = current?.name ||
        (new URLSearchParams(location.search).has("example") ? example?.title : null) ||
        root.querySelector(".mast small").textContent || "새 프로젝트";
      saveDialog.returnValue = "";
      saveDialog.showModal();
      return;
    }
    if (cmd === "export-project") {
      download(
        "project.satval-v2.json",
        JSON.stringify({ format: "satval-v2", model: m }, null, 2),
      );
      return;
    }
    if (cmd === "review-input") {
      const err = errors();
      root.querySelector("#studio-feedback").textContent = err.length
        ? err.join(" ")
        : "분석 시간과 시나리오 입력을 확인했습니다.";
      return;
    }
    if (cmd === "cancel") {
      template = "";
      draft = null;
      pending = null;
      notice = "";
      draw();
      return;
    }
    if (cmd === "add-stock") {
      const o = editObj();
      (o.v.stock ||= []).push({
        kind: "design_config",
        subject: "",
        origin: "",
      });
      inspector();
      store();
      return;
    }
    if (cmd.startsWith("del-stock-")) {
      editObj().v.stock.splice(Number(cmd.slice(10)), 1);
      inspector();
      store();
      return;
    }
    if (cmd.startsWith("asset-")) {
      const kind = cmd.slice(6),
        ident = id(kind);
      m.groups.push({
        id: ident,
        name:
          (kind === "sat" ? "위성 " : "지상국 ") +
          (m.groups.filter((g) => g.kind === kind).length + 1),
        kind,
      });
      if (kind === "sat") m.scenario.modes[ident] = "operational";
      if (m.page === "dfd") {
        pending = null;
        chooseObject(ident);
        canvas?.showGroup(ident);
      } else {
        renderActive();
        const profile = body.querySelector('[data-profile="' + ident + '"]');
        profile.open = true;
        profile.scrollIntoView({ block: "nearest" });
        store();
      }
      return;
    }
    if (cmd.startsWith("resmode-")) switchMode(cmd.slice(8));
    if (cmd === "res-add") {
      const type = root.querySelector("#new-resource-type").value;
      if (!C.attacker_resource_types.includes(type)) return;
      const ident = id("resource");
      let number = 1;
      while (m.resources.some((r) => r.name === tx(type) + " " + number)) number++;
      m.resources.push({
        id: ident,
        name: tx(type) + " " + number,
        type,
        mode: m.resourceMode,
      });
      m.resource = ident;
    }
    if (cmd === "res-delete") {
      m.resources = m.resources.filter((r) => r.id !== m.resource);
      for (const r of m.resources)
        if (r.mount) r.mount = r.mount.filter((x) => x !== m.resource);
      switchMode(m.resourceMode);
    }
    renderActive();
    store();
  }
  function placeAt(event) {
    const p = canvas?.point(event);
    if (p) putNode(groupAt(p.x, p.y) || byId(draft.asset), p.x, p.y);
  }
  root.addEventListener(
    "click",
    (e) => {
      if (
        pending &&
        template &&
        shape(template) !== "flow" &&
        e.target.closest("#studio-surface .react-flow__renderer") &&
        !e.target.closest(".react-flow__panel")
      ) {
        e.stopPropagation();
        placeAt(e);
      }
    },
    true,
  );
  root.addEventListener("click", (e) => {
    const showFlow = e.target.closest("[data-view-flow]");
    if (showFlow && m.edges.some(f => f.id === showFlow.dataset.viewFlow)) {
      m.selected = showFlow.dataset.viewFlow;
      changePage("dfd");
      return;
    }
    const toggle = e.target.closest("[data-family]");
    if (toggle) {
      const base = toggle.dataset.family;
      const states = search.trim() ? searchCollapsed : openFamilies;
      if (states.has(base)) states.delete(base);
      else states.add(base);
      const open = toggle.getAttribute("aria-expanded") !== "true";
      toggle.setAttribute("aria-expanded", String(open));
      document.getElementById(toggle.getAttribute("aria-controls")).hidden =
        !open;
      return;
    }
    const freq = e.target.closest("[data-remove-freq]");
    if (freq) {
      delete m.scenario.frequencies[freq.dataset.removeFreq];
      renderActive();
      store();
      return;
    }
    const b = e.target.closest("[data-page],[data-st],[data-do],[data-rid]");
    if (b?.dataset.page) {
      changePage(b.dataset.page);
      return;
    }
    if (b?.dataset.st) {
      pickTemplate(b.dataset.st);
      return;
    }
    if (b?.dataset.do) {
      action(b.dataset.do);
      return;
    }
    if (b?.dataset.rid) {
      m.resource = b.dataset.rid;
      draw();
      store();
      return;
    }
  });
  root.addEventListener("dblclick", (e) => {
    const row = e.target.closest("[data-st]");
    if (!row || !meta.has(row.dataset.st)) return;
    e.preventDefault();
    pickTemplate(row.dataset.st);
    if (shape(row.dataset.st) === "flow" || !draft) return;
    const group = byId(draft.asset);
    if (!group) return;
    putNode(group, ...autoPosition(group));
  });
  root.addEventListener("dragstart", (e) => {
    const t = e.target.closest("[data-st]");
    if (t) e.dataTransfer.setData("text/plain", t.dataset.st);
  });
  root.addEventListener("dragover", (e) => {
    if (e.target.closest("#studio-surface")) e.preventDefault();
  });
  root.addEventListener("drop", (e) => {
    const st = e.dataTransfer?.getData("text/plain");
    if (!canvas || scopePick || !e.target.closest("#studio-surface") || !meta.has(st))
      return;
    e.preventDefault();
    pickTemplate(st);
    if (shape(st) === "flow") {
      pending = { placing: true };
      notice = "출발 요소를 선택하세요.";
      paint();
      return;
    }
    placeAt(e);
  });
  document.addEventListener("keydown", (e) => {
    const target = e.target;
    const editing = target instanceof HTMLElement &&
      (target.isContentEditable || Boolean(target.closest("input, textarea, select, [contenteditable]")));
    if (editing || saveDialog.open) return;
    if ((e.ctrlKey || e.metaKey) && !e.shiftKey && e.key.toLowerCase() === "z") {
      e.preventDefault();
      undo();
    } else if ((e.key === "Delete" || e.key === "Backspace") && m.page === "dfd") {
      e.preventDefault();
      deleteSelected();
    }
  });
  const dockWidthKey = "satval-v2-dock-width";
  const shelfHeightKey = "satval-v2-shelf-height";
  try {
    const width = Number(localStorage.getItem(dockWidthKey));
    const height = Number(localStorage.getItem(shelfHeightKey));
    if (width >= 220 && width <= 800) root.style.setProperty("--dock-width", width + "px");
    if (height >= 100 && height <= 700) root.style.setProperty("--shelf-height", height + "px");
  } catch { /* Browser storage may be disabled. */ }
  let resizing = null;
  root.addEventListener("pointerdown", (e) => {
    const handle = e.target.closest(".dock-width-resizer, .dock-height-resizer");
    if (!handle) return;
    const work = handle.closest(".work");
    const dock = work?.querySelector(".edit-dock");
    if (!work || !dock) return;
    resizing = { kind: handle.classList.contains("dock-width-resizer") ? "width" : "height", work, dock };
    handle.setPointerCapture(e.pointerId);
    e.preventDefault();
  });
  root.addEventListener("pointermove", (e) => {
    if (!resizing) return;
    if (resizing.kind === "width") {
      const rect = resizing.work.getBoundingClientRect();
      const width = Math.max(220, Math.min(800, Math.min(rect.width - 320, rect.right - e.clientX)));
      root.style.setProperty("--dock-width", width + "px");
    } else {
      const rect = resizing.dock.getBoundingClientRect();
      const title = resizing.dock.querySelector(".panetitle")?.getBoundingClientRect().height || 32;
      const height = Math.max(100, Math.min(rect.height - 180, e.clientY - rect.top - title));
      root.style.setProperty("--shelf-height", height + "px");
    }
  });
  const finishResize = () => {
    if (!resizing) return;
    try {
      localStorage.setItem(resizing.kind === "width" ? dockWidthKey : shelfHeightKey,
        parseInt(root.style.getPropertyValue(resizing.kind === "width" ? "--dock-width" : "--shelf-height"), 10));
    } catch { /* Keep the size for this session. */ }
    resizing = null;
  };
  root.addEventListener("pointerup", finishResize);
  root.addEventListener("pointercancel", finishResize);
  root.addEventListener("keydown", (e) => {
    const handle = e.target.closest(".dock-width-resizer, .dock-height-resizer");
    if (!handle || !e.key.startsWith("Arrow")) return;
    const property = handle.classList.contains("dock-width-resizer") ? "--dock-width" : "--shelf-height";
    const value = parseInt(root.style.getPropertyValue(property), 10) || (property === "--dock-width" ? 300 : 220);
    const delta = e.key === "ArrowLeft" || e.key === "ArrowUp" ? -20 : 20;
    root.style.setProperty(property, Math.max(property === "--dock-width" ? 220 : 100, value + delta) + "px");
    e.preventDefault();
  });
  if (saved) checkModel(m);
  else restoreDraft();
  selectedIds = new Set(m.selected ? [m.selected] : []);
  resetUndo();
  if (example && query.get("view") === "graph") {
    changePage("result");
    await runAnalysis();
  } else {
    draw();
  }
}
start().catch((error) => {
  document.getElementById("studio-body").textContent =
    "편집기를 열 수 없습니다. " + error.message;
});
async function loadContract() {
  const response = await fetch("/api/v2/schema");
  if (!response.ok) throw Error("v2 입력 정의를 읽을 수 없습니다.");
  return response.json();
}
