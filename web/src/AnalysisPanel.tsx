import { useEffect, useMemo, useRef, useState } from "react";
import {
  Background,
  Controls,
  Handle,
  MarkerType,
  Position,
  ReactFlow,
} from "@xyflow/react";
import {
  Play,
  Square,
  ShieldCheck,
  GitBranch,
  Download,
  LoaderCircle,
  Search,
  AlertCircle,
  History,
  ArrowUpRight,
  FileText,
} from "lucide-react";
import { api, type Dict, type View } from "./types";
import { proofDisplayGraph, type ProofNodeRecord } from "./analysisGraph";
import DfdPathWindow from "./DfdPathWindow";
import PointingNotice from "./PointingNotice";

const ACTIVE = ["queued", "running", "cancelling"];
const STATE: Record<string, string> = {
  queued: "Queued",
  running: "Analyzing",
  cancelling: "Stopping",
  completed: "Completed",
  failed: "Run failed",
  cancelled: "Stopped",
  interrupted: "Interrupted",
};
const TITLES: Record<string, string> = {
  replayCmd: "Command replay",
  replayBus: "Bus command replay",
  spoofRF: "RF command spoofing",
  executeCommand: "Command execution",
  modifyOnBoardValues: "Onboard value manipulation",
  netAccess: "Service reached",
  execCode: "Code execution permission",
  lateralMovementComp: "Lateral movement between components",
  crosslinkHopComp: "Cross-satellite link movement",
  busSegregationExploit: "Cross internal-bus boundary",
  exploitCodeFlaws: "Exploit code flaw",
  componentFoothold: "Component foothold",
  initialAccess: "Initial access",
  theft: "Mission data exfiltration",
  denial: "Denial of service",
  impact: "Mission impact",
  backdoor: "Backdoor",
  activatedMaliciousCode: "Malicious code activation",
  acceptedCommand: "Accepted command",
  reconRFLinkInfo: "RF link information acquired",
  reconCommandingInfo: "Command information acquired",
  protocolOriginWeak: "Weak command-origin validation",
};
const titleOf = (label: string) =>
  TITLES[label.split("(")[0]] || label.split("(")[0];
const metric = (value: number) =>
  value === 0
    ? "0"
    : value < 0.001
      ? value.toExponential(3)
      : value.toPrecision(4);
const timeLabel = (value: string) => new Date(value).toLocaleString("en-US");

function EvidenceNode({ data }: { data: Dict }) {
  const node = data.proof as ProofNodeRecord;
  return (
    <div className={`proof-node ${node.type.toLowerCase()}`}>
      <Handle type="target" position={Position.Left} />
      <span>
        {node.type === "AND"
          ? "Rule · all prerequisites required"
          : node.type === "LEAF"
            ? "Input fact"
            : node.sparta_id || "Derived state"}
      </span>
      <strong>
        {node.type === "AND" ? node.label.split(" (")[0] : titleOf(node.label)}
      </strong>
      <code title={node.label}>{node.label}</code>
      <Handle type="source" position={Position.Right} />
    </div>
  );
}
const nodeTypes = { evidence: EvidenceNode };

function PathGraph({
  path,
  onSelect,
}: {
  path: Dict;
  onSelect: (id: number) => void;
}) {
  const [full, setFull] = useState(false);
  const graph = useMemo(
    () =>
      proofDisplayGraph(
        path.proof_nodes,
        path.proof_edges,
        full ? undefined : path.attack_sequence_node_ids,
      ),
    [path, full],
  );
  const nodes = graph.nodes.map((n) => ({
    id: String(n.id),
    type: "evidence",
    position: n.position,
    data: { proof: n },
    draggable: false,
  }));
  const edges = graph.edges.map((e) => ({
    id: `${e.source}-${e.target}`,
    source: String(e.source),
    target: String(e.target),
    markerEnd: { type: MarkerType.ArrowClosed, color: "#428d89" },
    style: { stroke: "#428d89", strokeWidth: 1.5 },
  }));
  return (
    <>
      <div className="analysis-section-head">
        <h3>Attack-path dependency graph</h3>
        <label className="analysis-inline">
          <input
            type="checkbox"
            checked={full}
            onChange={(e) => setFull(e.target.checked)}
          />{" "}
          Show all prerequisites and rules
        </label>
      </div>
      <p className="analysis-caption">
        Arrows run from prerequisites to results. Conditions converging on one result may all be
        required; the graph is not a chronological sequence. Select a node to view
        its evidence.
      </p>
      <div className="proof-canvas" aria-label="Selected attack-path graph">
        <ReactFlow
          key={path.path_id + String(full)}
          nodes={nodes}
          edges={edges}
          nodeTypes={nodeTypes}
          fitView
          minZoom={0.08}
          maxZoom={1.7}
          nodesConnectable={false}
          onNodeClick={(_, n) => onSelect(Number(n.id))}
          proOptions={{ hideAttribution: true }}
        >
          <Background gap={20} size={1} />
          <Controls showInteractive={false} />
        </ReactFlow>
      </div>
    </>
  );
}

export default function AnalysisPanel({
  view,
  busy,
  onEdit,
  onAsset,
  onFlowEdit,
  onConversion,
  onExamples,
}: {
  view: View;
  busy: boolean;
  onEdit: (mode: string) => void;
  onAsset: (id: string) => void;
  onFlowEdit: (id: string) => void;
  onConversion: () => void;
  onExamples: () => void;
}) {
  const [job, setJob] = useState<Dict | null>(null);
  const [history, setHistory] = useState<Dict[]>([]);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState("");
  const [inputIssues, setInputIssues] = useState<Dict[]>([]);
  const [result, setResult] = useState<Dict | null>(null);
  const [tab, setTab] = useState("threats");
  const [environment, setEnvironment] = useState("med");
  const [limit, setLimit] = useState(5000);
  const [search, setSearch] = useState("");
  const [threatFilter, setThreatFilter] = useState("");
  const [pathId, setPathId] = useState("");
  const [path, setPath] = useState<Dict | null>(null);
  const [nodeId, setNodeId] = useState<number | null>(null);
  const [visibleCount, setVisibleCount] = useState(50);
  const [log, setLog] = useState("");
  const [showDfdPath, setShowDfdPath] = useState(false);
  const userChoice = useRef(false);
  const active = !!job && ACTIVE.includes(job.state);
  const stale = !!job && job.input_key !== view.analysis_key;
  const goals = view.project.statements
    .filter((s) => s.fact?.predicate === "attackGoal")
    .map((s) => s.fact!.arguments[0]);
  const validation = view.issues.filter((i) => i.severity === "error");
  const unresolved = view.conversion.flows.filter(
    (f) => f.status === "logical",
  );
  const assetLabel = (id: string) =>
    view.graph.nodes.find((n) => n.id === id)?.label || id;
  useEffect(() => {
    setError("");
    setInputIssues([]);
  }, [view]);
  const loadHistory = () => api<Dict[]>("/analyses").then(setHistory);
  useEffect(() => {
    let live = true;
    api<Dict[]>("/analyses")
      .then((rows) => {
        if (!live) return;
        setHistory(rows);
        if (!userChoice.current)
          setJob(
            rows.find((j) => ACTIVE.includes(j.state)) ||
              rows.find((j) => j.input_key === view.analysis_key) ||
              rows.find(
                (j) => j.id === sessionStorage.getItem("satval.analysis.last"),
              ) ||
              null,
          );
      })
      .catch((e) => live && setError(e.message));
    return () => {
      live = false;
    };
  }, []);
  useEffect(() => {
    if (job?.id) {
      try {
        sessionStorage.setItem("satval.analysis.last", job.id);
      } catch {}
    }
  }, [job?.id]);
  useEffect(() => {
    if (!job || !active) return;
    let live = true;
    const poll = () =>
      api<Dict>(`/analyses/${job.id}`)
        .then((next) => {
          if (live) setJob(next);
        })
        .catch((e) => live && setError(e.message));
    const timer = setInterval(poll, 900);
    void poll();
    return () => {
      live = false;
      clearInterval(timer);
    };
  }, [job?.id, active]);
  useEffect(() => {
    setResult(null);
    setPath(null);
    setPathId("");
    setThreatFilter("");
    setInputIssues([]);
    if (!job || job.state !== "completed") return;
    let live = true;
    api<Dict>(`/analyses/${job.id}/result`)
      .then((data) => {
        if (live) {
          setResult(data);
          setPathId(data.paths[0]?.id || "");
          void loadHistory();
        }
      })
      .catch((e) => live && setError(e.message));
    return () => {
      live = false;
    };
  }, [job?.id, job?.state]);
  useEffect(() => {
    setPath(null);
    setShowDfdPath(false);
    setNodeId(null);
    if (!job || !pathId) return;
    let live = true;
    api<Dict>(`/analyses/${job.id}/paths/${pathId}`)
      .then((data) => {
        if (live) setPath(data);
      })
      .catch((e) => live && setError(e.message));
    return () => {
      live = false;
    };
  }, [job?.id, pathId]);
  useEffect(() => {
    if (!job || tab !== "records") return;
    let live = true;
    const fetchLog = () =>
      api<Dict>(`/analyses/${job.id}/log`)
        .then((r) => live && setLog(r.text))
        .catch((e) => live && setError(e.message));
    void fetchLog();
    const timer = active ? setInterval(fetchLog, 2000) : undefined;
    return () => {
      live = false;
      clearInterval(timer);
    };
  }, [job?.id, job?.state, tab]);
  const start = async () => {
    setStarting(true);
    setError("");
    setInputIssues([]);
    userChoice.current = true;
    try {
      const response = await fetch("/api/analyses", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          project: view.project,
          options: { environment, max_paths: limit },
        }),
      });
      const body = await response.json();
      if (!response.ok) {
        setInputIssues(body.issues || []);
        throw new Error(body.detail || "Could not start the analysis.");
      }
      setJob(body);
      setTab("threats");
      setSearch("");
      void loadHistory();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setStarting(false);
    }
  };
  const cancel = async () => {
    try {
      setJob(await api<Dict>(`/analyses/${job!.id}/cancel`, {}));
    } catch (e) {
      setError(String(e));
    }
  };
  const threatList: Dict[] = (result?.threats || []).filter((t: Dict) =>
    [
      t.technique,
      t.conclusion,
      ...t.assets.map(
        (id: string) =>
          result?.assets.find((a: Dict) => a.id === id)?.label || id,
      ),
    ]
      .join(" ")
      .toLowerCase()
      .includes(search.toLowerCase()),
  );
  const paths: Dict[] = (result?.paths || []).filter(
    (p: Dict) => !threatFilter || p.threat_ids.includes(threatFilter),
  );
  const selectedSummary = result?.paths.find((p: Dict) => p.id === pathId);
  const selectedNode = path?.proof_nodes.find((n: Dict) => n.id === nodeId);
  const byNode = new Map<number, Dict>(
    (path?.proof_nodes || []).map((n: Dict) => [n.id, n]),
  );
  const requirementIds = (id: number): number[] =>
    (path?.proof_edges || [])
      .filter((e: Dict) => e.from === id)
      .map((e: Dict) => e.to);
  const assetButtons = (label: string) =>
    result?.assets
      .filter(
        (a: Dict) =>
          label.includes(`(${a.id},`) ||
          label.includes(`,${a.id},`) ||
          label.includes(`,${a.id})`) ||
          label.includes(`(${a.id})`),
      )
      .map((a: Dict) => (
        <button
          key={a.id}
          disabled={stale || !view.graph.nodes.some((n) => n.id === a.id)}
          onClick={() => onAsset(a.id)}
        >
          {a.label}
          <ArrowUpRight size={13} />
        </button>
      ));
  return (
    <section className="analysis-page">
      {showDfdPath && path?.dfd && job && (
        <DfdPathWindow
          key={pathId}
          path={path}
          rank={selectedSummary?.rank}
          createdAt={job.created_at}
          onClose={() => setShowDfdPath(false)}
        />
      )}
      <div className="analysis-heading">
        <div>
          <span className="eyebrow">THREAT ANALYSIS</span>
          <h1>Threat analysis</h1>
          <p>
            The current DFD and scenario are used to check goal reachability and proof
            paths.
          </p>
        </div>
        <button
          className="primary"
          onClick={() => void start()}
          disabled={
            busy ||
            starting ||
            active ||
            validation.length > 0 ||
            goals.length === 0
          }
        >
          {starting || active ? (
            <LoaderCircle size={17} className="spin" />
          ) : (
            <Play size={17} />
          )}{" "}
          {active ? "Analysis running" : "Run analysis"}
        </button>
      </div>
      <div className="analysis-setup">
        <div>
          <strong>
            Current attack goals <span className="count-pill">{goals.length}</span>
          </strong>
          {goals.length ? (
            goals.map((g, i) => <code key={i}>{g}</code>)
          ) : (
            <p>Select an attack goal on a target element first.</p>
          )}
          <button className="text-button" onClick={() => onEdit("dfd")}>
            Check goals and conditions in DFD <ArrowUpRight size={13} />
          </button>
        </div>
        <label>
          Risk assessment environment
          <select
            value={environment}
            onChange={(e) => setEnvironment(e.target.value)}
            disabled={active}
          >
            <option value="low">Low</option>
            <option value="med">Medium · default</option>
            <option value="high">High</option>
          </select>
        </label>
        <label>
          Path enumeration limit per goal
          <select
            value={limit}
            onChange={(e) => setLimit(Number(e.target.value))}
            disabled={active}
          >
            <option value={100}>100</option>
            <option value={1000}>1,000</option>
            <option value={5000}>5,000</option>
          </select>
        </label>
      </div>
      {validation.length > 0 && (
        <div className="analysis-notice warning">
          <AlertCircle size={18} />
          <div>
            Validation errors {validation.length} must be resolved first.
            <button onClick={() => onEdit("dfd")}>DFD Review inputs</button>
            {validation.map((i, n) => (
              <p key={n}>{i.message}</p>
            ))}
          </div>
        </div>
      )}
      {unresolved.length > 0 && (
        <section
          className="analysis-flow-preflight"
          aria-label="Data flow analysis scope"
        >
          <div className="analysis-section-head">
            <h2>{unresolved.length} data flows with unspecified communication details</h2>
            <button onClick={onConversion}>View conversion status in DFD</button>
          </div>
          <p>
            You can analyze the current state. The following flows remain in the DFD, but
            the lines alone do not imply bus, network, or attacker access. Attack paths
            that need those communication conditions may be absent from this
            analysis.
          </p>
          <p className="analysis-caption">
            Connection details are optional. If the actual communication mode is known,
            specify internal-bus or network access. RF/ISL is calculated from terminal properties
            and the scenario. Failure to find a threat does not establish
            safety.
          </p>
          <ul className="analysis-unresolved-flows">
            {unresolved.map((f) => (
              <li key={f.id}>
                <div>
                  <strong>{f.label}</strong>
                  <span>
                    {assetLabel(f.source)} → {assetLabel(f.target)}
                  </span>
                  <code>
                    {f.source} → {f.target}
                  </code>
                </div>
                <button
                  aria-label={`${f.label} Connection settings`}
                  disabled={busy}
                  onClick={() => onFlowEdit(f.id)}
                >
                  Detailed settings
                </button>
              </li>
            ))}
          </ul>
          <div className="analysis-preflight-examples">
            <span>You can also open an analysis example with communication and security assumptions.</span>
            <button onClick={onExamples}>Open analysis example</button>
          </div>
        </section>
      )}
      {view.project.extensions.example_note && (
        <details className="analysis-notice analysis-assumptions">
          <summary>Example communication and security assumptions</summary>
          <p>{view.project.extensions.example_note}</p>
          {view.project.extensions.connection_assumptions?.map(
            (a: Dict, i: number) => (
              <p key={i}>
                <strong>{a.label}</strong> · {a.reason}
              </p>
            ),
          )}
          {view.project.extensions.security_assumptions?.map(
            (a: string, i: number) => (
              <p key={i}>{a}</p>
            ),
          )}
        </details>
      )}
      {error && (
        <div className="analysis-notice error" role="alert">
          <AlertCircle size={18} />
          <div>
            {inputIssues.length
              ? "Could not start the analysis. Check the items below."
              : error}
            {inputIssues.map((i, n) => (
              <p key={n}>{i.message}</p>
            ))}
          </div>
        </div>
      )}
      <div className="analysis-history">
        <History size={16} />
        <label htmlFor="analysis-history">Analysis history</label>
        <select
          id="analysis-history"
          value={job?.id || ""}
          onChange={(e) => {
            userChoice.current = true;
            setJob(history.find((j) => j.id === e.target.value) || null);
            setError("");
          }}
        >
          <option value="">Select a run</option>
          {history.map((h) => (
            <option key={h.id} value={h.id}>
              {h.project_name} · {timeLabel(h.created_at)} · {STATE[h.state]}
            </option>
          ))}
        </select>
        <span>Inputs and results from each run are retained.</span>
      </div>
      {stale && (
        <div className="analysis-notice warning">
          <AlertCircle size={18} />
          <p>
            This result uses inputs that differ from the current model. The DFD, scenario, or engine
            has changed. Run analysis again to see results for the current settings.
          </p>
        </div>
      )}
      {job && (
        <div
          className={`analysis-job ${active ? "running" : ""}`}
          role="status"
        >
          <div className="analysis-job-icon">
            {active ? (
              <LoaderCircle className="spin" size={22} />
            ) : (
              <ShieldCheck size={22} />
            )}
          </div>
          <div>
            <strong>
              {STATE[job.state]}
              {active && job.goal_index > 0
                ? ` · goal ${job.goal_index}/${job.goal_count}`
                : ""}
            </strong>
            <p>{job.message}</p>
            <small>
              {timeLabel(job.created_at)} · Assessment environment{" "}
              {job.options.environment.toUpperCase()} · Enumeration limit{" "}
              {job.options.max_paths.toLocaleString()}
            </small>
          </div>
          <div className="analysis-job-actions">
            {active ? (
              <button
                onClick={() => void cancel()}
                disabled={job.state === "cancelling"}
              >
                <Square size={14} />
                Stop analysis
              </button>
            ) : (
              <a className="button" href={`/api/analyses/${job.id}/download`}>
                <Download size={15} />
                Download run record
              </a>
            )}
            <button onClick={() => setTab("records")}>
              <FileText size={15} />
              Log
            </button>
          </div>
        </div>
      )}
      {!job && (
        <div className="analysis-empty">
          <ShieldCheck size={44} />
          <h2>Explore attack paths in the model</h2>
          <p>
            Analyze DFD components and properties together with physical scenario conditions.
            <br />
            Select Run analysis to display threats and proof paths to the
            selected goals.
          </p>
          <small>
            Local Docker Desktop and the wilbercui/mulval image are required.
          </small>
        </div>
      )}
      {result && (
        <>
          <PointingNotice report={result.rf_pointing} />
          <div className="analysis-metrics">
            <div>
              <span>Identified threats</span>
              <b>{result.threats.length}</b>
              <small>Grouped by technique and result</small>
            </div>
            <div>
              <span>Attack paths</span>
              <b>{result.paths.length}</b>
              <small>Representative proofs with duplicate technique combinations grouped</small>
            </div>
            <div>
              <span>Reached goals</span>
              <b>
                {result.goals.filter((g: Dict) => g.reachable).length}
                <small> / {result.goals.length}</small>
              </b>
              <small>Among selected goals</small>
            </div>
          </div>
          <p className="analysis-caption">{result.scope}</p>
          {!!result.connection_coverage?.logical_count && (
            <p className="notice warning">
              This run includes Generic data flows without communication details:{" "}
              {result.connection_coverage.logical_count}.
              These flows remain in the diagram and were not used as communication-access facts.
              Paths depending on those conditions may not be found.
            </p>
          )}
        </>
      )}
      {job && (
        <>
          <div className="analysis-tabs" role="tablist">
            <button
              role="tab"
              aria-selected={tab === "threats"}
              onClick={() => setTab("threats")}
            >
              <ShieldCheck size={16} />
              Identified threats{result ? ` ${result.threats.length}` : ""}
            </button>
            <button
              role="tab"
              aria-selected={tab === "paths"}
              onClick={() => setTab("paths")}
            >
              <GitBranch size={16} />
              Attack paths{result ? ` ${result.paths.length}` : ""}
            </button>
            <button
              role="tab"
              aria-selected={tab === "records"}
              onClick={() => setTab("records")}
            >
              <FileText size={16} />
              Inputs and run record
            </button>
          </div>
          {result?.goals.some((g: Dict) => !g.reachable) && (
            <div className="analysis-notice warning">
              <AlertCircle size={18} />
              <div>
                <strong>No path was found for some goals.</strong>
                <p>
                  The goals were not derived from the current inputs and analysis period.
                  Review input conditions for possible branches in Inputs and run record.
                  analysis.
                </p>
                {result.goals
                  .filter((g: Dict) => !g.reachable)
                  .map((g: Dict) => (
                    <code key={g.id}>{g.goal}</code>
                  ))}
              </div>
            </div>
          )}
          {tab === "threats" && result && (
            <div className="analysis-card">
              <div className="analysis-section-head">
                <h2>Identified threats</h2>
                <label className="analysis-search">
                  <Search size={16} />
                  <input
                    aria-label="Search threats"
                    placeholder="Search by technique ID, component, or result"
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                  />
                </label>
              </div>
              <div className="analysis-table-scroll">
                <table className="analysis-table">
                  <thead>
                    <tr>
                      <th>Technique</th>
                      <th>Subsequent result</th>
                      <th>Related components</th>
                      <th>Evidence</th>
                    </tr>
                  </thead>
                  <tbody>
                    {threatList.map((t) => (
                      <tr key={t.id}>
                        <td>
                          <span className="technique-badge">{t.technique}</span>
                        </td>
                        <td>
                          <strong>{titleOf(t.conclusion)}</strong>
                          <code>{t.conclusion}</code>
                        </td>
                        <td>
                          {t.assets.map((id: string) => (
                            <span className="asset-chip" key={id}>
                              {result.assets.find((a: Dict) => a.id === id)
                                ?.label || id}
                            </span>
                          ))}
                        </td>
                        <td>
                          <button
                            onClick={() => {
                              setThreatFilter(t.id);
                              setPathId(t.path_ids[0] || "");
                              setTab("paths");
                              setVisibleCount(50);
                            }}
                          >
                            {t.path_ids.length} related paths
                          </button>
                          <details>
                            <summary>Rules and prerequisites</summary>
                            {t.rules.map((r: Dict, i: number) => (
                              <div className="rule-evidence" key={i}>
                                <code>{r.label}</code>
                                <ul>
                                  {r.prerequisites.map(
                                    (p: string, j: number) => (
                                      <li key={j}>
                                        <code>{p}</code>
                                      </li>
                                    ),
                                  )}
                                </ul>
                              </div>
                            ))}
                          </details>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {threatList.length === 0 && (
                <p className="analysis-empty-small">
                  No threats to show. Check the search filters or whether the goal was
                  reached.
                </p>
              )}
            </div>
          )}
          {tab === "paths" && result && (
            <>
              {result.goals.some((g: Dict) => g.enumeration?.truncated) && (
                <div className="analysis-notice warning">
                  The path enumeration limit was reached. Displayed paths are only some of the
                  possible paths.
                </div>
              )}
              <p className="analysis-caption">
                {result.enumeration_note} Relative risk uses the existing NRS and temporal opportunity calculations
                as a comparison metric.
              </p>
              {threatFilter && (
                <div className="analysis-filter">
                  <span>
                    {
                      result.threats.find((t: Dict) => t.id === threatFilter)
                        ?.technique
                    }{" "}
                    Showing related paths only
                  </span>
                  <button
                    onClick={() => {
                      setThreatFilter("");
                      setPathId(result.paths[0]?.id || "");
                    }}
                  >
                    Clear filter
                  </button>
                </div>
              )}
              {paths.length === 0 ? (
                <div className="analysis-card analysis-empty-small">
                  No representative attack paths to display. Check the goal, inputs, and
                  enumeration limit.
                </div>
              ) : (
                <div className="analysis-path-layout">
                  <aside
                    className="analysis-path-list"
                    aria-label="Attack-path list"
                  >
                    {paths.slice(0, visibleCount).map((p) => (
                      <button
                        className={p.id === pathId ? "selected" : ""}
                        key={p.id}
                        onClick={() => setPathId(p.id)}
                      >
                        <span>
                          Path {p.rank}
                          <b>{metric(p.risk)}</b>
                        </span>
                        <strong>{titleOf(p.goal)}</strong>
                        <code>{p.goal}</code>
                        <small>
                          {p.threat_ids.length} threats · {p.proof_nodes} proof nodes
                        </small>
                      </button>
                    ))}
                    {paths.length > visibleCount && (
                      <button onClick={() => setVisibleCount((v) => v + 50)}>
                        Show more paths ({visibleCount}/{paths.length})
                      </button>
                    )}
                  </aside>
                  <div className="analysis-path-detail analysis-card">
                    {!path ? (
                      <p>
                        <LoaderCircle size={16} className="spin" /> Load path
                        Loading…
                      </p>
                    ) : (
                      <>
                        <div className="analysis-section-head">
                          <h2>path {selectedSummary?.rank}</h2>
                          <span className="risk-value">
                            Relative risk {metric(selectedSummary?.risk || 0)}
                          </span>
                        </div>
                        <code className="goal-code">
                          {selectedSummary?.goal}
                        </code>
                        <button
                          className="dfd-path-open"
                          disabled={!path.dfd}
                          onClick={() => setShowDfdPath(true)}
                        >
                          <GitBranch size={17} /> View path in DFD
                        </button>
                        {!path.dfd && (
                          <p className="hint">
                            This run has no DFD snapshot. Run a new analysis
                            to create one.
                          </p>
                        )}
                        <PathGraph
                          key={pathId}
                          path={path}
                          onSelect={setNodeId}
                        />
                        {selectedNode ? (
                          <div className="selected-proof">
                            <h3>
                              {selectedNode.type === "LEAF"
                                ? "Input fact"
                                : "Evidence for selected result"}
                            </h3>
                            <code>{selectedNode.label}</code>
                            <div className="asset-actions">
                              {assetButtons(selectedNode.label)}
                            </div>
                            {requirementIds(selectedNode.id).map((id) => {
                              const n = byNode.get(id);
                              return (
                                n && (
                                  <details open key={id}>
                                    <summary>
                                      {n.type === "AND"
                                        ? n.label
                                        : "Required condition: " + n.label}
                                    </summary>
                                    <ul>
                                      {(n.type === "AND"
                                        ? requirementIds(id)
                                        : [id]
                                      ).map((c) => (
                                        <li key={c}>
                                          <button
                                            className="evidence-link"
                                            onClick={() => setNodeId(c)}
                                          >
                                            {byNode.get(c)?.label}
                                          </button>
                                        </li>
                                      ))}
                                    </ul>
                                  </details>
                                )
                              );
                            })}
                            {selectedNode.type === "LEAF" && (
                              <p>
                                Provided by the model, scenario, or rule catalog at run time.
                                This is an input fact.
                              </p>
                            )}
                          </div>
                        ) : (
                          <p className="analysis-caption">
                            Select a graph node to see the applied rule and its
                            prerequisites.
                          </p>
                        )}
                        <details className="temporal-evidence">
                          <summary>
                            {path.link_evidence?.length || 0} RF/ISL contact records ·{" "}
                            {path.temporal_opportunities.length} ordering conditions
                          </summary>
                          {path.link_evidence?.map((link: Dict, i: number) => (
                            <div key={`link-${i}`}>
                              <code>{link.link}</code>
                              <p>
                                Total contact time {link.total_duration_sec} seconds ·{" "}
                                {link.total_passes}sampled windows · UTC
                              </p>
                              {link.windows?.map((w: Dict, j: number) => (
                                <p key={j}>
                                  {w.start} → {w.end} ({w.duration_sec} seconds
                                  {w.duration_sec === 0 ? ", instantaneous sample" : ""})
                                </p>
                              ))}
                            </div>
                          ))}
                          {!!path.link_evidence?.length && (
                            <p className="hint">
                              Contacts were calculated at {path.sample_step_seconds}-second
                              intervals. Link availability and attack-step
                              temporal order are separate.
                            </p>
                          )}
                          {path.temporal_opportunities.length ? (
                            path.temporal_opportunities.map(
                              (t: Dict, i: number) => (
                                <div key={i}>
                                  <code>{t.relation}</code>
                                  <p>
                                    Opportunity factor {metric(t.factor)} · Valid duration{" "}
                                    {t.duration_sec} seconds
                                  </p>
                                  {t.consumed_links?.map((l: string) => (
                                    <code key={l}>{l}</code>
                                  ))}
                                </div>
                              ),
                            )
                          ) : (
                            <p>
                              This path has no separate ordering or chaining-time condition.
                              This does not mean no RF contact occurred.
                            </p>
                          )}
                        </details>
                      </>
                    )}
                  </div>
                </div>
              )}
            </>
          )}
          {tab === "records" && (
            <div className="analysis-card">
              <h2>Analysis inputs and run record</h2>
              <dl className="analysis-records">
                <dt>Project</dt>
                <dd>{job.project_name}</dd>
                <dt>rule SHA-256</dt>
                <dd>
                  <code>{job.rules_sha256}</code>
                </dd>
                <dt>Run time</dt>
                <dd>{timeLabel(job.created_at)}</dd>
                <dt>Completion time</dt>
                <dd>
                  {job.finished_at ? timeLabel(job.finished_at) : "In progress"}
                </dd>
              </dl>
              <p>
                The download includes the DFD project, static.P, scenario.yaml,
                rule snapshot, calculated inputs, per-goal graphs and paths, and logs.
              </p>
              {result?.input_contracts && (
                <details>
                  <summary>Check input conditions for possible goal branches</summary>
                  <p>
                    This list does not contain prerequisites for every attack. Other
                    rule branches may reach the goal. Add only facts verified in the
                    actual system.
                  </p>
                  <div className="contract-tags">
                    {result.input_contracts.missing_contract_types_on_possible_goal_branches?.map(
                      (name: string) => (
                        <code key={name}>{name}</code>
                      ),
                    )}
                  </div>
                </details>
              )}
              {result && result.warnings.length > 0 && (
                <details>
                  <summary>{result.warnings.length} input warnings</summary>
                  <ul>
                    {result.warnings.map((w: Dict, i: number) => (
                      <li key={i}>{w.message}</li>
                    ))}
                  </ul>
                </details>
              )}
              <h3>
                Run log <small>Last 24 KB</small>
              </h3>
              <pre className="analysis-log">
                {log || "No run log is available yet."}
              </pre>
            </div>
          )}
          {active && tab !== "records" && (
            <div className="analysis-empty-small">
              <LoaderCircle size={20} className="spin" /> Results appear automatically when the analysis finishes.
              This run uses the inputs present when it started, even if you edit the model
              in another view.
            </div>
          )}
          {job.state === "completed" && !result && (
            <p className="analysis-empty-small">Loading results…</p>
          )}
        </>
      )}
    </section>
  );
}
