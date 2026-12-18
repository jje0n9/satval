import { useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import { ProofExplorer } from "./proof";
import { ProofMap } from "./ProofMap";
import { projectDfd } from "./dfdCanvas";
import { lex } from "./values";
import { loadStudyInputs, operationalProject, studyNames as names } from "./operationalProject";
const name = id => names[id] || id;
const text = value => lex[value] || value;
const pages = {dfd: "System DFD", scenario: "Scenario", actor: "Attacker assumptions", result: "Attack graph"};
const cases = {baseline: "Baseline inputs", without_frame: "Without uplink frame fact", without_entry: "Without entry fact"};


function ScopeFields({items}) {
  return <dl className="proof-scope">{items.map(([key,value]) =>
    <div key={key}><dt>{key}</dt><dd>{value}</dd></div>)}</dl>;
}

function Scenario({inputs}) {
  const {settings, orbit} = inputs;
  const ground = orbit.entities.ground_station;
  return <section className="scenario-block">
    <h3>Analysis scope</h3><ScopeFields items={[["Analysis start (UTC)",orbit.time.start_utc],
      ["Analysis end (UTC)",orbit.time.end_utc],["Calculation interval",orbit.time.step_seconds + "seconds"],
      ["Entry element",name(settings.entry_points[0])],["Target element",name(settings.goal.target)],["Final goal",settings.goal.technique + " · Configuration manipulation"]]} />
    {orbit.entities.satellite.map(s => <section key={s.id}><h3>{name(s.id)}</h3>
      <ScopeFields items={[["Initial mode",text(settings.initial_modes[s.id])],["Orbit input","TLE"]]} />
      <pre>{s.orbit.tle.line1 + "\n" + s.orbit.tle.line2}</pre></section>)}
    <h3>{name(ground.id)}</h3><ScopeFields items={[["Latitude",ground.location.lat_deg + "°"],["Longitude",ground.location.lon_deg + "°"],
      ["Altitude",ground.location.alt_m + " m"]]} />
    {settings.station_operations.map(r => <p key={r.station + r.satellite}>{name(r.satellite)} Operation window · {r.start_utc} – {r.end_utc}</p>)}
  </section>;
}

function Actor({settings}) {
  const actor = settings.attacker;
  return <section className="scenario-block"><h3>Initially held resources</h3>{actor.initial_control.map(r =>
    <div key={r.id}><ScopeFields items={[["Resource",name(r.id)],["Type",text(r.type)]]}/>
      {actor.credentials.filter(c => c.resource === r.id).map(c => <ScopeFields key={c.service + c.use}
        items={[["Target element",name(c.service)],["Permission scope",text(c.use)]]} />)}</div>)}</section>;
}

async function read(url, options) {
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok) throw Error(data.detail || "Could not load the example.");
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
  if (inputError) return <p role="alert">{inputError} <button className="ctl" onClick={() => setInputLoad(i => i+1)}>Reload inputs</button></p>;
  if (!inputs) return <p className="status" role="status">Loading example inputs.</p>;
  const {settings} = inputs;
  const entryId = settings.entry_points[0], targetId = settings.goal.target;
  if (page === "dfd") return <div className="analysis-result"><ProofMap diagram={diagram} names={names} entryId={entryId} targetId={targetId}/></div>;
  if (page === "scenario") return <div className="analysis-result"><Scenario inputs={inputs}/></div>;
  if (page === "actor") return <div className="analysis-result"><Actor settings={settings}/></div>;
  const scope = {entryId, targetId, entryName:name(entryId), targetName:name(targetId), goalTitle:settings.goal.technique + " · Configuration manipulation",
    frameFlow:report?.frame_flow, names, values:lex};
  const calculating = !report && !runError;
  return <div className="analysis-result"><div className="analysis-toolbar">
    <ScopeFields items={[["Entry element",scope.entryName],["Target element",scope.targetName],["Final goal",scope.goalTitle],
      ["Attacker assumptions",settings.attacker.initial_control.map(r => name(r.id)).join(", ")]]} />
    <div className="actions"><a id="proof-edit-link" className="ctl" href="?example=operational-editor">Open in editor</a>
      <a className="ctl" href="?example=operational-editor&amp;window=no-contact&amp;view=graph">View no-contact result</a>
      <button type="button" className="ctl" data-recalculate disabled={calculating} onClick={() => setRun(i => i+1)}>Recalculate</button></div></div>
    <p className="status" role="status" data-study-status>{runError ? "Calculation failed. " + runError :
      calculating ? "Calculating orbital contacts and goal evidence." :
      report.time.start_utc + " – " + report.time.end_utc + " · " + report.time.step_seconds + " second interval · " +
        report.contacts.map(c => name(c.flow) + " frame-contact samples: " + c.frame_count).join(" · ")}</p>
    {report && <div className="study-comparisons">{report.runs.map(r =>
      <div key={r.case} data-case={r.case}><h3>{cases[r.case]}</h3><strong>{r.reachable ? "Goal reached" : "Goal not reached"}</strong><small>static.P · {r.facts} facts</small></div>)}</div>}
    {report?.graph.reachable && <ProofExplorer proof={report.graph} scope={scope} diagram={diagram} priority={report.priority}
      initialTab={({"dfd-path": "dfd", priority: "priority"})[new URLSearchParams(location.search).get("view")] || "logic"}/>}
  </div>;
}

export function showOperationalProof(root, body) {
  root.classList.add("proof-study");
  root.querySelector(".mast small").textContent = "Operational satellite · link verification example";
  root.querySelector("#studio-count").textContent = "Verification example · read-only";
  createRoot(body).render(<Study root={root}/>);
}
