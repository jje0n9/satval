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
  queued: "준비 중",
  running: "분석 중",
  cancelling: "중지 중",
  completed: "완료",
  failed: "실행 실패",
  cancelled: "중지됨",
  interrupted: "중단됨",
};
const TITLES: Record<string, string> = {
  replayCmd: "명령 재전송",
  replayBus: "버스 명령 재전송",
  spoofRF: "RF 명령 위조",
  executeCommand: "명령 실행",
  modifyOnBoardValues: "탑재 값 변조",
  netAccess: "서비스 도달",
  execCode: "코드 실행 권한",
  lateralMovementComp: "구성요소 간 횡적 이동",
  crosslinkHopComp: "위성 간 링크 이동",
  busSegregationExploit: "내부 버스 경계 통과",
  exploitCodeFlaws: "코드 결함 악용",
  componentFoothold: "구성요소 접근 기반",
  initialAccess: "초기 접근",
  theft: "임무 데이터 유출",
  denial: "서비스 거부",
  impact: "임무 영향",
  backdoor: "백도어",
  activatedMaliciousCode: "악성 코드 활성화",
  acceptedCommand: "수용된 명령",
  reconRFLinkInfo: "RF 링크 정보 확보",
  reconCommandingInfo: "명령 정보 확보",
  protocolOriginWeak: "명령 출처 검증 취약",
};
const titleOf = (label: string) =>
  TITLES[label.split("(")[0]] || label.split("(")[0];
const metric = (value: number) =>
  value === 0
    ? "0"
    : value < 0.001
      ? value.toExponential(3)
      : value.toPrecision(4);
const timeLabel = (value: string) => new Date(value).toLocaleString();

function EvidenceNode({ data }: { data: Dict }) {
  const node = data.proof as ProofNodeRecord;
  return (
    <div className={`proof-node ${node.type.toLowerCase()}`}>
      <Handle type="target" position={Position.Left} />
      <span>
        {node.type === "AND"
          ? "규칙 · 모든 조건 필요"
          : node.type === "LEAF"
            ? "입력 사실"
            : node.sparta_id || "도출 상태"}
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
        <h3>공격 경로 연결 구조</h3>
        <label className="analysis-inline">
          <input
            type="checkbox"
            checked={full}
            onChange={(e) => setFull(e.target.checked)}
          />{" "}
          전체 조건·규칙 표시
        </label>
      </div>
      <p className="analysis-caption">
        화살표는 전제조건 → 후속 결과입니다. 같은 결과로 모이는 조건은 함께
        필요할 수 있으며, 시간순 실행 순서를 뜻하지 않습니다. 노드를 선택하면
        근거가 표시됩니다.
      </p>
      <div className="proof-canvas" aria-label="선택한 공격 경로 그래프">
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
        throw new Error(body.detail || "분석을 시작하지 못했습니다.");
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
          <h1>위협 분석</h1>
          <p>
            현재 DFD와 시나리오로 공격 목표의 도달 가능성과 근거 경로를
            확인합니다.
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
          {active ? "분석 실행 중" : "분석 실행"}
        </button>
      </div>
      <div className="analysis-setup">
        <div>
          <strong>
            현재 공격 목표 <span className="count-pill">{goals.length}</span>
          </strong>
          {goals.length ? (
            goals.map((g, i) => <code key={i}>{g}</code>)
          ) : (
            <p>Target 요소에서 공격 목표를 먼저 설정하세요.</p>
          )}
          <button className="text-button" onClick={() => onEdit("dfd")}>
            DFD에서 목표·조건 확인 <ArrowUpRight size={13} />
          </button>
        </div>
        <label>
          위험도 평가 환경
          <select
            value={environment}
            onChange={(e) => setEnvironment(e.target.value)}
            disabled={active}
          >
            <option value="low">Low</option>
            <option value="med">Medium · 기본</option>
            <option value="high">High</option>
          </select>
        </label>
        <label>
          목표별 경로 탐색 상한
          <select
            value={limit}
            onChange={(e) => setLimit(Number(e.target.value))}
            disabled={active}
          >
            <option value={100}>100개</option>
            <option value={1000}>1,000개</option>
            <option value={5000}>5,000개</option>
          </select>
        </label>
      </div>
      {validation.length > 0 && (
        <div className="analysis-notice warning">
          <AlertCircle size={18} />
          <div>
            입력 검증 오류 {validation.length}개를 먼저 해결해 주세요.
            <button onClick={() => onEdit("dfd")}>DFD 입력 확인</button>
            {validation.map((i, n) => (
              <p key={n}>{i.message}</p>
            ))}
          </div>
        </div>
      )}
      {unresolved.length > 0 && (
        <section
          className="analysis-flow-preflight"
          aria-label="데이터 흐름 분석 범위"
        >
          <div className="analysis-section-head">
            <h2>Data flow {unresolved.length}개 · 통신 세부 조건 미지정</h2>
            <button onClick={onConversion}>DFD에서 변환 상태 보기</button>
          </div>
          <p>
            현재 상태로 분석할 수 있습니다. 아래 흐름은 DFD에 보존되지만,
            선만으로 버스 접근·네트워크 접근·공격 권한을 가정하지 않습니다. 해당
            통신 조건이 필요한 공격 경로는 현재 분석에 포함되지 않을 수
            있습니다.
          </p>
          <p className="analysis-caption">
            연결 설정은 선택 사항입니다. 실제 통신 방식을 알고 있다면 내부
            버스나 네트워크 접근으로 구체화할 수 있습니다. RF·ISL은 단말 속성과
            시나리오로 별도 계산합니다. 위협 미식별은 안전하다는 판정이
            아닙니다.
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
                  aria-label={`${f.label} 연결 설정`}
                  disabled={busy}
                  onClick={() => onFlowEdit(f.id)}
                >
                  세부 설정
                </button>
              </li>
            ))}
          </ul>
          <div className="analysis-preflight-examples">
            <span>통신·보안 가정을 포함한 분석 예제도 열 수 있습니다.</span>
            <button onClick={onExamples}>분석 예제 열기</button>
          </div>
        </section>
      )}
      {view.project.extensions.example_note && (
        <details className="analysis-notice analysis-assumptions">
          <summary>예제의 통신·보안 가정</summary>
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
              ? "분석을 시작하지 못했습니다. 아래 항목을 확인하세요."
              : error}
            {inputIssues.map((i, n) => (
              <p key={n}>{i.message}</p>
            ))}
          </div>
        </div>
      )}
      <div className="analysis-history">
        <History size={16} />
        <label htmlFor="analysis-history">분석 기록</label>
        <select
          id="analysis-history"
          value={job?.id || ""}
          onChange={(e) => {
            userChoice.current = true;
            setJob(history.find((j) => j.id === e.target.value) || null);
            setError("");
          }}
        >
          <option value="">실행 기록 선택</option>
          {history.map((h) => (
            <option key={h.id} value={h.id}>
              {h.project_name} · {timeLabel(h.created_at)} · {STATE[h.state]}
            </option>
          ))}
        </select>
        <span>실행 당시 입력과 결과를 보관합니다.</span>
      </div>
      {stale && (
        <div className="analysis-notice warning">
          <AlertCircle size={18} />
          <p>
            현재 모델과 다른 입력의 결과입니다. DFD·시나리오 또는 분석 엔진이
            변경되었습니다. 현재 설정의 결과를 보려면 새로 분석하세요.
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
                ? ` · 목표 ${job.goal_index}/${job.goal_count}`
                : ""}
            </strong>
            <p>{job.message}</p>
            <small>
              {timeLabel(job.created_at)} · 평가 환경{" "}
              {job.options.environment.toUpperCase()} · 탐색 상한{" "}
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
                분석 중지
              </button>
            ) : (
              <a className="button" href={`/api/analyses/${job.id}/download`}>
                <Download size={15} />
                실행 기록 다운로드
              </a>
            )}
            <button onClick={() => setTab("records")}>
              <FileText size={15} />
              로그
            </button>
          </div>
        </div>
      )}
      {!job && (
        <div className="analysis-empty">
          <ShieldCheck size={44} />
          <h2>모델을 공격 경로로 확인하세요</h2>
          <p>
            DFD의 구성요소·속성과 시나리오의 물리 조건을 함께 분석합니다.
            <br />
            위의 분석 실행을 누르면 위협 목록과 목표까지의 근거 경로가
            표시됩니다.
          </p>
          <small>
            로컬 Docker Desktop과 wilbercui/mulval 이미지가 필요합니다.
          </small>
        </div>
      )}
      {result && (
        <>
          <PointingNotice report={result.rf_pointing} />
          <div className="analysis-metrics">
            <div>
              <span>식별된 위협</span>
              <b>{result.threats.length}</b>
              <small>기법·후속 결과 기준</small>
            </div>
            <div>
              <span>공격 경로</span>
              <b>{result.paths.length}</b>
              <small>중복 기법 조합을 묶은 대표 증명</small>
            </div>
            <div>
              <span>도달한 목표</span>
              <b>
                {result.goals.filter((g: Dict) => g.reachable).length}
                <small> / {result.goals.length}</small>
              </b>
              <small>설정한 목표 기준</small>
            </div>
          </div>
          <p className="analysis-caption">{result.scope}</p>
          {!!result.connection_coverage?.logical_count && (
            <p className="notice warning">
              이 실행에는 통신 세부 조건이 없는 Data flow{" "}
              {result.connection_coverage.logical_count}개가 포함되어 있습니다.
              이 흐름은 도식에 보존되며 통신 접근 사실로는 사용되지 않았습니다.
              해당 조건에 의존하는 경로는 식별되지 않을 수 있습니다.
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
              식별된 위협{result ? ` ${result.threats.length}` : ""}
            </button>
            <button
              role="tab"
              aria-selected={tab === "paths"}
              onClick={() => setTab("paths")}
            >
              <GitBranch size={16} />
              공격 경로{result ? ` ${result.paths.length}` : ""}
            </button>
            <button
              role="tab"
              aria-selected={tab === "records"}
              onClick={() => setTab("records")}
            >
              <FileText size={16} />
              입력·실행 기록
            </button>
          </div>
          {result?.goals.some((g: Dict) => !g.reachable) && (
            <div className="analysis-notice warning">
              <AlertCircle size={18} />
              <div>
                <strong>일부 목표의 도달 경로가 식별되지 않았습니다.</strong>
                <p>
                  현재 입력과 분석 기간에서 목표가 도출되지 않았다는 뜻입니다.
                  입력·실행 기록에서 가능한 분기의 입력 조건을 검토할 수
                  있습니다.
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
                <h2>식별된 위협</h2>
                <label className="analysis-search">
                  <Search size={16} />
                  <input
                    aria-label="위협 검색"
                    placeholder="기법 ID, 구성요소, 후속 결과 검색"
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                  />
                </label>
              </div>
              <div className="analysis-table-scroll">
                <table className="analysis-table">
                  <thead>
                    <tr>
                      <th>기법</th>
                      <th>후속 결과</th>
                      <th>관련 구성요소</th>
                      <th>근거</th>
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
                            관련 경로 {t.path_ids.length}개
                          </button>
                          <details>
                            <summary>규칙·전제조건</summary>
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
                  표시할 위협이 없습니다. 검색 조건 또는 목표 도달 여부를
                  확인하세요.
                </p>
              )}
            </div>
          )}
          {tab === "paths" && result && (
            <>
              {result.goals.some((g: Dict) => g.enumeration?.truncated) && (
                <div className="analysis-notice warning">
                  경로 탐색 상한에 도달했습니다. 표시된 경로는 전체 가능한
                  경로의 일부입니다.
                </div>
              )}
              <p className="analysis-caption">
                {result.enumeration_note} 위험도는 기존 NRS와 시간 기회 계산을
                사용한 비교 지표입니다.
              </p>
              {threatFilter && (
                <div className="analysis-filter">
                  <span>
                    {
                      result.threats.find((t: Dict) => t.id === threatFilter)
                        ?.technique
                    }{" "}
                    관련 경로만 표시 중
                  </span>
                  <button
                    onClick={() => {
                      setThreatFilter("");
                      setPathId(result.paths[0]?.id || "");
                    }}
                  >
                    필터 해제
                  </button>
                </div>
              )}
              {paths.length === 0 ? (
                <div className="analysis-card analysis-empty-small">
                  표시할 대표 공격 경로가 없습니다. 목표와 입력 조건, 탐색
                  상한을 확인하세요.
                </div>
              ) : (
                <div className="analysis-path-layout">
                  <aside
                    className="analysis-path-list"
                    aria-label="공격 경로 목록"
                  >
                    {paths.slice(0, visibleCount).map((p) => (
                      <button
                        className={p.id === pathId ? "selected" : ""}
                        key={p.id}
                        onClick={() => setPathId(p.id)}
                      >
                        <span>
                          경로 {p.rank}
                          <b>{metric(p.risk)}</b>
                        </span>
                        <strong>{titleOf(p.goal)}</strong>
                        <code>{p.goal}</code>
                        <small>
                          위협 {p.threat_ids.length}개 · 증명 노드{" "}
                          {p.proof_nodes}개
                        </small>
                      </button>
                    ))}
                    {paths.length > visibleCount && (
                      <button onClick={() => setVisibleCount((v) => v + 50)}>
                        경로 더 보기 ({visibleCount}/{paths.length})
                      </button>
                    )}
                  </aside>
                  <div className="analysis-path-detail analysis-card">
                    {!path ? (
                      <p>
                        <LoaderCircle size={16} className="spin" /> 경로를
                        불러오는 중…
                      </p>
                    ) : (
                      <>
                        <div className="analysis-section-head">
                          <h2>경로 {selectedSummary?.rank}</h2>
                          <span className="risk-value">
                            상대 위험도 {metric(selectedSummary?.risk || 0)}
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
                          <GitBranch size={17} /> DFD에서 경로 보기
                        </button>
                        {!path.dfd && (
                          <p className="hint">
                            이 기록에는 DFD 스냅샷이 없습니다. 새 분석을 실행해
                            주세요.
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
                                ? "입력 사실"
                                : "선택한 결과의 근거"}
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
                                        : "필요 조건: " + n.label}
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
                                실행 당시의 모델·시나리오 또는 규칙 사전에
                                제공된 사실입니다.
                              </p>
                            )}
                          </div>
                        ) : (
                          <p className="analysis-caption">
                            그래프에서 노드를 선택하면 적용 규칙과 필요한
                            전제조건을 확인할 수 있습니다.
                          </p>
                        )}
                        <details className="temporal-evidence">
                          <summary>
                            RF·ISL 접촉 근거 {path.link_evidence?.length || 0}개
                            · 순서·연쇄 조건{" "}
                            {path.temporal_opportunities.length}개
                          </summary>
                          {path.link_evidence?.map((link: Dict, i: number) => (
                            <div key={`link-${i}`}>
                              <code>{link.link}</code>
                              <p>
                                총 접촉 시간 {link.total_duration_sec}초 ·{" "}
                                {link.total_passes}개 표본 구간 · UTC
                              </p>
                              {link.windows?.map((w: Dict, j: number) => (
                                <p key={j}>
                                  {w.start} → {w.end} ({w.duration_sec}초
                                  {w.duration_sec === 0 ? ", 순간 표본" : ""})
                                </p>
                              ))}
                            </div>
                          ))}
                          {!!path.link_evidence?.length && (
                            <p className="hint">
                              시나리오 표본 간격 {path.sample_step_seconds}초로
                              계산한 접촉입니다. 각 링크의 가용성과 공격 단계의
                              시간 순서는 별개입니다.
                            </p>
                          )}
                          {path.temporal_opportunities.length ? (
                            path.temporal_opportunities.map(
                              (t: Dict, i: number) => (
                                <div key={i}>
                                  <code>{t.relation}</code>
                                  <p>
                                    기회 계수 {metric(t.factor)} · 유효 기간{" "}
                                    {t.duration_sec}초
                                  </p>
                                  {t.consumed_links?.map((l: string) => (
                                    <code key={l}>{l}</code>
                                  ))}
                                </div>
                              ),
                            )
                          ) : (
                            <p>
                              이 경로에는 별도의 순서·연쇄 시간 조건이 없습니다.
                              일반 RF 접촉이 없다는 뜻은 아닙니다.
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
              <h2>분석 입력과 실행 기록</h2>
              <dl className="analysis-records">
                <dt>프로젝트</dt>
                <dd>{job.project_name}</dd>
                <dt>규칙 SHA-256</dt>
                <dd>
                  <code>{job.rules_sha256}</code>
                </dd>
                <dt>실행 시각</dt>
                <dd>{timeLabel(job.created_at)}</dd>
                <dt>완료 시각</dt>
                <dd>
                  {job.finished_at ? timeLabel(job.finished_at) : "진행 중"}
                </dd>
              </dl>
              <p>
                다운로드에는 실행 당시 DFD 프로젝트, static.P, scenario.yaml,
                규칙 스냅샷, 계산 입력, 목표별 그래프·경로와 로그가 포함됩니다.
              </p>
              {result?.input_contracts && (
                <details>
                  <summary>가능한 목표 분기의 입력 조건 점검</summary>
                  <p>
                    아래 목록은 모든 공격에 필수인 조건 목록이 아닙니다. 다른
                    규칙 분기로 목표에 도달할 수도 있으므로, 실제 시스템에서
                    확인한 사실만 추가하세요.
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
                  <summary>입력 주의 사항 {result.warnings.length}개</summary>
                  <ul>
                    {result.warnings.map((w: Dict, i: number) => (
                      <li key={i}>{w.message}</li>
                    ))}
                  </ul>
                </details>
              )}
              <h3>
                실행 로그 <small>최근 24 KB</small>
              </h3>
              <pre className="analysis-log">
                {log || "아직 실행 로그가 없습니다."}
              </pre>
            </div>
          )}
          {active && tab !== "records" && (
            <div className="analysis-empty-small">
              <LoaderCircle size={20} className="spin" /> 분석이 완료되면 결과가
              자동으로 표시됩니다. 다른 화면에서 모델을 편집해도 이 실행은 시작
              당시 입력을 사용합니다.
            </div>
          )}
          {job.state === "completed" && !result && (
            <p className="analysis-empty-small">결과를 불러오는 중…</p>
          )}
        </>
      )}
    </section>
  );
}
