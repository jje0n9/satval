import { useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import { ProofExplorer } from "./proof";
import { ProofMap } from "./ProofMap";
import { projectDfd } from "./dfdCanvas";
import { lex } from "./values";
import { loadStudyInputs, operationalProject, studyNames as names } from "./operationalProject";
const name = id => names[id] || id;
const text = value => lex[value] || value;
const pages = {dfd: "시스템 DFD", scenario: "시나리오", actor: "공격자 가정", result: "공격 그래프"};
const cases = {baseline: "기본 입력", without_frame: "상향 프레임 사실 제외", without_entry: "시작 요소 사실 제외"};


function ScopeFields({items}) {
  return <dl className="proof-scope">{items.map(([key,value]) =>
    <div key={key}><dt>{key}</dt><dd>{value}</dd></div>)}</dl>;
}

function Scenario({inputs}) {
  const {settings, orbit} = inputs;
  const ground = orbit.entities.ground_station;
  return <section className="scenario-block">
    <h3>분석 범위</h3><ScopeFields items={[["분석 시작 (UTC)",orbit.time.start_utc],
      ["분석 종료 (UTC)",orbit.time.end_utc],["계산 간격",orbit.time.step_seconds + "초"],
      ["시작 요소",name(settings.entry_points[0])],["목표 요소",name(settings.goal.target)],["최종 목표",settings.goal.technique + " · 설정 조작"]]} />
    {orbit.entities.satellite.map(s => <section key={s.id}><h3>{name(s.id)}</h3>
      <ScopeFields items={[["시작 모드",text(settings.initial_modes[s.id])],["궤도 입력","TLE"]]} />
      <pre>{s.orbit.tle.line1 + "\n" + s.orbit.tle.line2}</pre></section>)}
    <h3>{name(ground.id)}</h3><ScopeFields items={[["위도",ground.location.lat_deg + "°"],["경도",ground.location.lon_deg + "°"],
      ["고도",ground.location.alt_m + " m"]]} />
    {settings.station_operations.map(r => <p key={r.station + r.satellite}>{name(r.satellite)} 운용 시간 · {r.start_utc} – {r.end_utc}</p>)}
  </section>;
}

function Actor({settings}) {
  const actor = settings.attacker;
  return <section className="scenario-block"><h3>초기 보유 자원</h3>{actor.initial_control.map(r =>
    <div key={r.id}><ScopeFields items={[["자원",name(r.id)],["종류",text(r.type)]]}/>
      {actor.credentials.filter(c => c.resource === r.id).map(c => <ScopeFields key={c.service + c.use}
        items={[["적용 요소",name(c.service)],["권한 범위",text(c.use)]]} />)}</div>)}</section>;
}

async function read(url, options) {
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok) throw Error(data.detail || "예시를 불러오지 못했습니다.");
  return data;
}

function Study({root}) {
  const [page, setPage] = useState("result");
  const [inputs, setInputs] = useState(null), [inputError, setInputError] = useState("");
  const [report, setReport] = useState(null), [runError, setRunError] = useState("");
  const [run, setRun] = useState(0), [inputLoad, setInputLoad] = useState(0);
  useEffect(() => {
    const nav = root.querySelector("nav.rail");
    const change = e => { const key = e.target.closest("[data-page]")?.dataset.page; if (pages[key]) setPage(key); };
    nav.addEventListener("click", change);
    return () => nav.removeEventListener("click", change);
  }, [root]);
  useEffect(() => {
    for (const b of root.querySelectorAll("nav [data-page]"))
      b.setAttribute("aria-current", b.dataset.page === page ? "page" : "false");
    root.querySelector("#studio-heading").textContent = pages[page];
  }, [root, page]);
  useEffect(() => {
    setInputError("");
    loadStudyInputs().then(setInputs).catch(e => setInputError(e.message));
  }, [inputLoad]);
  useEffect(() => {
    setReport(null); setRunError("");
    read("/api/v2/examples/operational-proof", {method:"POST"}).then(setReport).catch(e => setRunError(e.message));
  }, [run]);
  const diagram = useMemo(() => inputs && projectDfd(operationalProject(inputs).model, () => "proc", text), [inputs]);
  if (inputError) return <p role="alert">{inputError} <button className="ctl" onClick={() => setInputLoad(i => i+1)}>입력 다시 열기</button></p>;
  if (!inputs) return <p className="status" role="status">예시 입력을 불러오는 중입니다.</p>;
  const {settings} = inputs;
  const entryId = settings.entry_points[0], targetId = settings.goal.target;
  if (page === "dfd") return <div className="analysis-result"><ProofMap diagram={diagram} names={names} entryId={entryId} targetId={targetId}/></div>;
  if (page === "scenario") return <div className="analysis-result"><Scenario inputs={inputs}/></div>;
  if (page === "actor") return <div className="analysis-result"><Actor settings={settings}/></div>;
  const scope = {entryId, targetId, entryName:name(entryId), targetName:name(targetId), goalTitle:settings.goal.technique + " · 설정 조작",
    frameFlow:report?.frame_flow, names, values:lex};
  const calculating = !report && !runError;
  return <div className="analysis-result"><div className="analysis-toolbar">
    <ScopeFields items={[["시작 요소",scope.entryName],["목표 요소",scope.targetName],["최종 목표",scope.goalTitle],
      ["공격자 가정",settings.attacker.initial_control.map(r => name(r.id)).join(", ")]]} />
    <div className="actions"><a id="proof-edit-link" className="ctl" href="?example=operational-editor">편집기로 열기</a>
      <a className="ctl" href="?example=operational-editor&amp;window=no-contact&amp;view=graph">비접촉 구간 결과 보기</a>
      <button type="button" className="ctl" data-recalculate disabled={calculating} onClick={() => setRun(i => i+1)}>다시 계산</button></div></div>
    <p className="status" role="status" data-study-status>{runError ? "계산을 완료하지 못했습니다. " + runError :
      calculating ? "궤도 접촉과 목표 도출 근거를 계산하고 있습니다." :
      report.time.start_utc + " – " + report.time.end_utc + " · " + report.time.step_seconds + "초 간격 · " +
        report.contacts.map(c => name(c.flow) + " 프레임 접촉 샘플 " + c.frame_count + "개").join(" · ")}</p>
    {report && <div className="study-comparisons">{report.runs.map(r =>
      <div key={r.case} data-case={r.case}><h3>{cases[r.case]}</h3><strong>{r.reachable ? "목표 도달" : "목표 미도달"}</strong><small>static.P · {r.facts}개 사실</small></div>)}</div>}
    {report?.graph.reachable && <ProofExplorer proof={report.graph} scope={scope} diagram={diagram} priority={report.priority}
      initialTab={({"dfd-path": "dfd", priority: "priority"})[new URLSearchParams(location.search).get("view")] || "logic"}/>}
  </div>;
}

export function showOperationalProof(root, body) {
  root.classList.add("proof-study");
  root.querySelector(".mast small").textContent = "운용 위성 · 링크 검증 예시";
  root.querySelector("#studio-count").textContent = "검증 예시 · 읽기 전용";
  createRoot(body).render(<Study root={root}/>);
}
