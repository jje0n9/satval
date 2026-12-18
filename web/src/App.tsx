import {
  lazy,
  Suspense,
  useCallback,
  useEffect,
  useRef,
  useState,
} from "react";
import type { ReactFlowInstance } from "@xyflow/react";
import {
  Orbit,
  FolderOpen,
  Save,
  Download,
  Undo2,
  Redo2,
  Plus,
  Shield,
  Workflow,
  Settings2,
  ChevronDown,
  ChevronUp,
  Check,
  CircleAlert,
  Code2,
  FileJson,
  Upload,
  X,
  ArrowUpRight,
  Link2,
} from "lucide-react";
import Canvas, { AssetIcon } from "./Canvas";
import Inspector from "./Inspector";
import { ConversionPanel, StaticEditor } from "./ConversionPanel";
import { displayFlows } from "./physicalFlows";
import PointingNotice from "./PointingNotice";
import Palette from "./Palette";
const AnalysisPanel = lazy(() => import("./AnalysisPanel"));
import { Modal, AddNodeForm, FlowForm, FactForm } from "./Forms";
import { SettingsForm } from "./Fields";
import {
  api,
  download,
  KINDS,
  type View,
  type Catalog,
  type Dict,
} from "./types";

const DRAFT_KEY = "satval.editor.draft.v1";
const EMPTY_CATALOG: Catalog = {
  onboard_functions: {},
  storage_materials: {},
  public_source_groups: [],
  goal_templates: [],
  capabilities: {},
  fact_forms: {},
  component_templates: {},
  saved: [],
};
const issueLabels: Record<string, string> = {
  missing_goal: "공격 목표가 아직 지정되지 않았습니다.",
  missing_entry: "공격 시작점 Entry를 지정하세요.",
  attacker_count: "물리 공격자 1개가 필요합니다.",
  satellite_count: "물리 위성을 1개 이상 추가하세요.",
  missing_tle: "위성 TLE Line 1과 Line 2를 입력하세요.",
  time_order: "종료 시각은 시작 시각 이후여야 합니다.",
  frequency_reference:
    "장비의 주파수 이름을 시나리오 주파수 목록에 등록하세요.",
  design_flow: "설계 흐름은 static.P에 통신 가능 사실로 추출되지 않습니다.",
  diagram_only_node: "이 DFD 요소에는 분석용 속성 또는 소속 설정이 필요합니다.",
};

export default function App() {
  const [view, setView] = useState<View | null>(null);
  const [catalog, setCatalog] = useState(EMPTY_CATALOG);
  const [busy, setBusy] = useState(false);
  const [physical, setPhysical] = useState<Dict | null>(null);
  const [physicalStatus, setPhysicalStatus] = useState("");
  const [showPhysical, setShowPhysical] = useState(true);
  const [error, setError] = useState("");
  const [toast, setToast] = useState("");
  const [selected, setSelected] = useState<string | null>(null);
  const [modal, setModal] = useState<Dict | null>(null);
  const [mode, setMode] = useState("dfd");
  const [bottom, setBottom] = useState("validation");
  const [expanded, setExpanded] = useState(false);
  const [loadKey, setLoadKey] = useState(0);
  const [savedId, setSavedId] = useState<string | null>(null);
  const [savedHash, setSavedHash] = useState("");
  const [history, setHistory] = useState<{ past: View[]; future: View[] }>({
    past: [],
    future: [],
  });
  const current = useRef<View | null>(null);
  const locked = useRef(false);
  const flow = useRef<ReactFlowInstance | null>(null);
  const importRef = useRef<HTMLInputElement>(null);
  const [bootFailed, setBootFailed] = useState(false);
  const install = useCallback((next: View) => {
    current.current = next;
    setView(next);
  }, []);
  useEffect(() => {
    if (!view) return;
    let live = true;
    setPhysical(null);
    if (Object.keys(view.project.scenario).length === 0) {
      setPhysicalStatus("RF·ISL 계산에는 시나리오 설정이 필요합니다.");
      return;
    }
    setPhysicalStatus("RF·ISL 계산 중…");
    const snapshot = view;
    const timer = setTimeout(() => {
      api<Dict>("/project/physical", { project: snapshot.project })
        .then((result) => {
          if (live && current.current?.physical_key === result.fingerprint) {
            setPhysical(result);
            setPhysicalStatus(`계산된 RF·ISL ${result.flows.length}개`);
          }
        })
        .catch((err) => {
          if (live) setPhysicalStatus(String(err).replace(/^Error: /, ""));
        });
    }, 200);
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [view?.physical_key]);
  const displayed = view
    ? {
        ...view,
        graph: {
          ...view.graph,
          flows: displayFlows(
            view.graph.flows,
            showPhysical && physical?.fingerprint === view.physical_key
              ? physical.flows
              : [],
            view.project.diagram.flow_metadata,
          ),
        },
      }
    : null;
  const dirty = !!view && JSON.stringify(view.project) !== savedHash;
  const notice = (message: string) => {
    setToast(message);
  };
  useEffect(() => {
    if (toast) {
      const timer = setTimeout(() => setToast(""), 4000);
      return () => clearTimeout(timer);
    }
  }, [toast]);
  useEffect(() => {
    let live = true;
    (async () => {
      try {
        const cat = await api<Catalog>("/bootstrap");
        if (!live) return;
        setCatalog(cat);
        let initial: View;
        let draft: Dict | null = null;
        try {
          draft = JSON.parse(localStorage.getItem(DRAFT_KEY) || "null");
        } catch {}
        if (draft) {
          if (draft.project?.diagram?.layout_version !== 2)
            localStorage.setItem(
              DRAFT_KEY + ".flat-backup",
              JSON.stringify(draft),
            );
          try {
            initial = await api<View>("/project/view", {
              project: draft.project,
            });
            setSavedId(draft.savedId || null);
            setSavedHash(draft.savedHash || "");
            notice("이 브라우저의 작업을 복원했습니다.");
          } catch {
            initial = await api<View>("/examples/space_dfd");
            notice("복원할 수 없는 임시 저장 대신 예제를 열었습니다.");
          }
        } else initial = await api<View>("/examples/space_dfd");
        if (live) install(initial);
      } catch (err) {
        if (live) {
          setError(String(err));
          setBootFailed(true);
        }
      }
    })();
    return () => {
      live = false;
    };
  }, [install]);
  useEffect(() => {
    if (!view) return;
    try {
      localStorage.setItem(
        DRAFT_KEY,
        JSON.stringify({ project: view.project, savedId, savedHash }),
      );
    } catch {
      setError(
        "브라우저 임시 저장 공간이 부족합니다. 로컬 저장 또는 프로젝트 다운로드를 사용하세요.",
      );
    }
  }, [view, savedId, savedHash]);
  useEffect(() => {
    const warn = (event: BeforeUnloadEvent) => {
      if (dirty) {
        event.preventDefault();
      }
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);

  const run = async <T,>(work: () => Promise<T>): Promise<T | undefined> => {
    if (locked.current) return;
    locked.current = true;
    setBusy(true);
    setError("");
    try {
      return await work();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      return undefined;
    } finally {
      locked.current = false;
      setBusy(false);
    }
  };
  const command = async (operation: Dict) => {
    const result = await run(async () => {
      const old = current.current!;
      const next = await api<View>("/project/edit", {
        project: old.project,
        operation,
      });
      if (operation.type !== "layout" || operation.positions)
        setHistory((h) => ({ past: [...h.past.slice(-49), old], future: [] }));
      install(next);
      return true;
    });
    return result === true;
  };
  const save = async () => {
    await run(async () => {
      const snapshot = current.current!;
      const result = await api<{ id: string }>("/saved", {
        id: savedId,
        project: snapshot.project,
      });
      setSavedId(result.id);
      setSavedHash(JSON.stringify(snapshot.project));
      notice("이 PC에 프로젝트를 저장했습니다.");
    });
  };
  const undo = () => {
    if (locked.current || !history.past.length) return;
    const old = history.past.at(-1)!;
    setHistory((h) => ({
      past: h.past.slice(0, -1),
      future: [current.current!, ...h.future],
    }));
    install(old);
  };
  const redo = () => {
    if (locked.current || !history.future.length) return;
    const next = history.future[0];
    setHistory((h) => ({
      past: [...h.past, current.current!],
      future: h.future.slice(1),
    }));
    install(next);
  };
  useEffect(() => {
    const keys = (e: KeyboardEvent) => {
      if (!(e.ctrlKey || e.metaKey)) return;
      if (e.key.toLowerCase() === "s") {
        e.preventDefault();
        void save();
      }
      if (
        e.key.toLowerCase() === "z" &&
        !(
          e.target instanceof HTMLElement &&
          e.target.closest("input,textarea,select,[contenteditable]")
        )
      ) {
        e.preventDefault();
        e.shiftKey ? redo() : undo();
      }
    };
    window.addEventListener("keydown", keys);
    return () => window.removeEventListener("keydown", keys);
  });

  const replace = (next: View, id: string | null = null) => {
    install(next);
    setSavedId(id);
    setSavedHash(id ? JSON.stringify(next.project) : "");
    setHistory({ past: [], future: [] });
    setSelected(null);
    setLoadKey((k) => k + 1);
    setModal(null);
    setMode("dfd");
  };
  const canReplace = () =>
    !dirty ||
    confirm("현재 작업은 로컬 저장하지 않았습니다. 다른 모델을 열까요?");
  const openProject = async (path: string, id: string | null = null) => {
    if (!canReplace()) return;
    await run(async () => replace(await api<View>(path), id));
  };
  const importFiles = async (files: FileList | null) => {
    if (!files?.length || !canReplace()) return;
    await run(async () => {
      const all = await Promise.all(
        Array.from(files).map(async (f) => ({
          name: f.name,
          text: await f.text(),
        })),
      );
      const next =
        all.length === 1 && all[0].name.endsWith(".json")
          ? await api<View>("/project/view", {
              project: JSON.parse(all[0].text),
            })
          : await api<View>("/project/import", { files: all });
      replace(next);
      notice(
        all.length === 1 && all[0].name.toLowerCase().endsWith(".p")
          ? "static.P를 열었습니다. 분석 시나리오를 복원하려면 scenario.yaml도 함께 열어 주세요."
          : "파일을 가져왔습니다.",
      );
    });
    if (importRef.current) importRef.current.value = "";
  };
  const openDialog = async () => {
    await run(async () => {
      const saved = await api<Catalog["saved"]>("/saved");
      setCatalog((c) => ({ ...c, saved }));
      setModal({ type: "open" });
    });
  };
  const exportZip = async () => {
    await run(async () => {
      const response = await fetch("/api/project/export", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ project: current.current!.project }),
      });
      if (!response.ok) {
        const result = await response.json();
        setExpanded(true);
        setBottom("validation");
        throw new Error(result.detail);
      }
      download(await response.blob(), "satval-inputs.zip");
      notice("분석 입력 ZIP을 다운로드했습니다.");
    });
  };
  const position = () => {
    const region = view?.graph.boundaries.find((b) => b.id === selected);
    if (region) return { x: region.x + 32, y: region.y + 72 };
    const canvas = document.querySelector(".canvas")?.getBoundingClientRect();
    return flow.current && canvas
      ? flow.current.screenToFlowPosition({
          x: canvas.x + canvas.width / 2 - 100,
          y: canvas.y + canvas.height / 2 - 50,
        })
      : { x: 0, y: 0 };
  };
  const addBoundary = async () => {
    const p = position();
    await command({
      type: "boundary",
      spatial: true,
      label: "새 신뢰 경계",
      x: p.x - 40,
      y: p.y - 80,
      width: 520,
      height: 330,
      members: [],
    });
  };
  const initFlow = (instance: ReactFlowInstance) => {
    flow.current = instance;
    const viewport = current.current?.graph.viewport;
    if (
      viewport &&
      JSON.stringify(viewport) !== JSON.stringify({ x: 0, y: 0, zoom: 1 })
    )
      setTimeout(() => void instance.setViewport(viewport), 80);
  };
  const errors = view?.issues.filter((i) => i.severity === "error").length || 0;
  const warnings = (view?.issues.length || 0) - errors;
  if (!view)
    return (
      <div className="loading">
        <Orbit size={40} />
        <h2>SatVAL</h2>
        <p>
          {bootFailed
            ? "편집기를 열 수 없습니다."
            : "시스템 모델을 불러오는 중…"}
        </p>
        {error && <p className="form-error">{error}</p>}
        {bootFailed && (
          <button onClick={() => location.reload()}>다시 시도</button>
        )}
      </div>
    );
  return (
    <div className="app-shell">
      <header className="app-header">
        <a className="brand" href="#" onClick={(e) => e.preventDefault()}>
          <Orbit size={25} />
          <b>SatVAL</b>
          <span>MODEL STUDIO</span>
        </a>
        <nav>
          <button
            className={mode === "dfd" ? "active" : ""}
            onClick={() => setMode("dfd")}
          >
            <Workflow size={16} />
            DFD 모델
          </button>
          <button
            className={mode === "scenario" ? "active" : ""}
            onClick={() => setMode("scenario")}
          >
            <Settings2 size={16} />
            시나리오 설정
          </button>
          <button
            className={mode === "analysis" ? "active" : ""}
            onClick={() => setMode("analysis")}
          >
            <Shield size={16} />
            위협 분석
          </button>
        </nav>
        <div className="local-badge">
          <i />
          로컬 워크스페이스
        </div>
      </header>
      <div className="project-toolbar">
        <div className="project-identity">
          <span className="project-icon">
            <Workflow size={21} />
          </span>
          <div>
            <input
              aria-label="프로젝트 이름"
              key={view.project.name}
              defaultValue={view.project.name}
              onBlur={(e) => {
                if (e.target.value !== view.project.name) {
                  void command({
                    type: "rename_project",
                    name: e.target.value,
                  });
                }
              }}
              onKeyDown={(e) => {
                if (e.key === "Enter") e.currentTarget.blur();
              }}
            />
            <span>
              {busy
                ? "변경 적용 중…"
                : dirty
                  ? "저장하지 않은 변경 사항"
                  : "로컬에 저장됨"}
              <i className={dirty ? "unsaved" : "saved"} />
            </span>
          </div>
        </div>
        <div className="toolbar-actions">
          <button onClick={() => void openDialog()} disabled={busy}>
            <FolderOpen size={16} />
            열기
          </button>
          <button onClick={() => void save()} disabled={busy}>
            <Save size={16} />
            저장
          </button>
          <button
            className="primary"
            onClick={() => setModal({ type: "export" })}
            disabled={busy}
          >
            <Download size={16} />
            내보내기
            <ChevronDown size={13} />
          </button>
        </div>
      </div>
      {error && (
        <div className="error-banner" role="alert">
          <CircleAlert size={17} />
          <span>{error}</span>
          <button aria-label="오류 닫기" onClick={() => setError("")}>
            <X size={16} />
          </button>
        </div>
      )}
      <main className="workspace" aria-busy={busy}>
        {mode === "dfd" ? (
          <>
            <aside className="palette">
              <div className="panel-title">
                <Plus size={16} />
                요소 라이브러리
              </div>
              <div className="palette-content">
                <Palette
                  catalog={catalog}
                  busy={busy}
                  boundary={() => void addBoundary()}
                  add={(kind) =>
                    setModal({
                      type: "node",
                      kind,
                      position: position(),
                      parent: view.graph.nodes.find(
                        (n) => n.id === selected && n.container,
                      )?.id,
                    })
                  }
                />
                <div className="asset-list">
                  <span className="eyebrow">
                    모델 요소 <b>{view.graph.nodes.length}</b>
                  </span>
                  {view.graph.nodes.map((n) => (
                    <button
                      key={n.id}
                      className={selected === n.id ? "active" : ""}
                      onClick={() => {
                        setSelected(n.id);
                        void flow.current?.fitView({
                          nodes: [{ id: n.id }],
                          maxZoom: 1.1,
                          duration: 250,
                          padding: 1,
                        });
                      }}
                    >
                      <AssetIcon kind={n.kind} size={13} />
                      <span>{n.label}</span>
                      {n.entry && <i className="entry-dot" />}
                      {n.target && <i className="target-dot" />}
                    </button>
                  ))}
                </div>
              </div>
            </aside>
            <section className="editor-main">
              <div className="canvas-toolbar">
                <div>
                  <span className="canvas-title">시스템 다이어그램</span>
                  <span className="count">
                    {view.graph.nodes.length} 요소 · 편집 연결{" "}
                    {view.graph.flows.length}개 · 계산{" "}
                    {
                      displayed!.graph.flows.filter(
                        (f) => f.origin === "computed",
                      ).length
                    }
                    개
                  </span>
                </div>
                <div className="canvas-tools">
                  <button
                    className="icon-button"
                    aria-label="실행 취소"
                    title="실행 취소 · Ctrl+Z"
                    disabled={!history.past.length || busy}
                    onClick={undo}
                  >
                    <Undo2 size={17} />
                  </button>
                  <button
                    className="icon-button"
                    aria-label="다시 실행"
                    title="다시 실행 · Ctrl+Shift+Z"
                    disabled={!history.future.length || busy}
                    onClick={redo}
                  >
                    <Redo2 size={17} />
                  </button>
                  <span className="tool-separator" />
                  <button
                    className="small"
                    title="출발·도착 요소를 목록에서 선택해 연결합니다. 요소의 연결점을 드래그해도 같은 설정을 열 수 있습니다. RF·ISL 물리 연결은 시나리오로 계산합니다."
                    disabled={!view.graph.nodes.length || busy}
                    onClick={() => setModal({ type: "flow" })}
                  >
                    <Link2 size={14} />
                    연결 추가
                  </button>
                </div>
              </div>
              <div className="physical-status">
                <label className="inline-check">
                  <input
                    type="checkbox"
                    checked={showPhysical}
                    onChange={(e) => setShowPhysical(e.target.checked)}
                  />
                  계산된 RF·ISL 표시
                </label>
                <span>{physicalStatus}</span>
                <span className="hint">
                  회색 실선: 설계 흐름 · 회색 점선: 분석 제외 주석 · 청록 실선:
                  계산된 RF·ISL
                </span>
              </div>
              {physical?.fingerprint === view.physical_key &&
                physical.unmapped_links?.length > 0 && (
                  <details className="physical-notices">
                    <summary>
                      RF·ISL 단말 미지정 연결 {physical.unmapped_links.length}개
                    </summary>
                    <p>
                      통신 가능한 자산 쌍이지만 단말이 지정되지 않았습니다. 아래
                      영역에 해당 통신 요소를 배치하면 연결선이 표시됩니다.
                    </p>
                    {physical.unmapped_links.map((link: Dict) => (
                      <div
                        key={`${link.source_host}/${link.target_host}/${link.direction}`}
                      >
                        <span>
                          {link.source_host} → {link.target_host} ·{" "}
                          {link.direction === "isl"
                            ? "ISL"
                            : link.direction === "uplink"
                              ? "RF 업링크"
                              : "RF 다운링크"}
                        </span>
                        {link.missing_hosts.map((id: string) => (
                          <button
                            className="small"
                            key={id}
                            onClick={() => setSelected(id)}
                          >
                            {view.graph.nodes.find((n) => n.id === id)?.label ||
                              id}
                            : {link.kind.toUpperCase()} 단말 미지정
                          </button>
                        ))}
                      </div>
                    ))}
                  </details>
                )}
              {physical?.fingerprint === view.physical_key && (
                <PointingNotice report={physical.rf_pointing} />
              )}
              <Canvas
                {...{ command, selected, loadKey, busy }}
                view={displayed!}
                select={setSelected}
                connect={(connection) =>
                  setModal({ type: "flow", initial: connection })
                }
                ready={initFlow}
              />
              <section className={`output-panel ${expanded ? "expanded" : ""}`}>
                <div className="output-tabs">
                  <div>
                    {[
                      ["validation", "입력 검증"],
                      ["conversion", "DFD ↔ 분석 입력"],
                      ["static", "static.P"],
                      ["scenario", "scenario.yaml"],
                    ].map(([key, label]) => (
                      <button
                        key={key}
                        className={bottom === key ? "active" : ""}
                        onClick={() => {
                          setBottom(key);
                          setExpanded(true);
                        }}
                      >
                        {key === "validation" ? (
                          <CircleAlert size={14} />
                        ) : (
                          <Code2 size={14} />
                        )}
                        <span>{label}</span>
                        {key === "validation" && (
                          <b
                            className={errors ? "error-count" : "warning-count"}
                          >
                            {view.issues.length}
                          </b>
                        )}
                      </button>
                    ))}
                  </div>
                  <button
                    className="icon-button"
                    aria-label={
                      expanded ? "검증 패널 접기" : "검증 패널 펼치기"
                    }
                    onClick={() => setExpanded(!expanded)}
                  >
                    {expanded ? (
                      <ChevronDown size={17} />
                    ) : (
                      <ChevronUp size={17} />
                    )}
                  </button>
                </div>
                {expanded && (
                  <div className="output-content">
                    {bottom === "validation" ? (
                      <>
                        {!view.issues.length ? (
                          <div className="validation-ok">
                            <Check size={19} />
                            입력 검증을 통과했습니다. 분석 입력으로 내보낼 수
                            있습니다.
                          </div>
                        ) : (
                          view.issues.map((issue, i) => (
                            <button
                              className={`issue ${issue.severity}`}
                              key={i}
                              onClick={() => {
                                if (
                                  view.graph.nodes.some(
                                    (n) => n.id === issue.location,
                                  )
                                )
                                  setSelected(issue.location);
                              }}
                            >
                              <span>
                                {issue.severity === "error" ? "오류" : "주의"}
                              </span>
                              <div>
                                {issueLabels[issue.code] || issue.message}
                                <small>
                                  {issue.location} · {issue.code}
                                </small>
                              </div>
                            </button>
                          ))
                        )}
                      </>
                    ) : bottom === "conversion" ? (
                      <ConversionPanel view={view} select={setSelected} />
                    ) : bottom === "static" ? (
                      <StaticEditor view={view} command={command} busy={busy} />
                    ) : (
                      <pre>{view.scenario_text}</pre>
                    )}
                  </div>
                )}
              </section>
            </section>
            {selected && (
              <Inspector
                {...{ selected, catalog, command, busy }}
                view={displayed!}
                modal={setModal}
                close={() => setSelected(null)}
              />
            )}
          </>
        ) : mode === "analysis" ? (
          <Suspense
            fallback={
              <div className="analysis-page">분석 화면을 불러오는 중…</div>
            }
          >
            <AnalysisPanel
              view={view}
              busy={busy}
              onEdit={setMode}
              onFlowEdit={(id) => {
                const targetFlow = view.graph.flows.find((f) => f.id === id);
                if (targetFlow) setModal({ type: "flow", flow: targetFlow });
              }}
              onConversion={() => {
                setMode("dfd");
                setBottom("conversion");
                setExpanded(true);
              }}
              onExamples={() => void openDialog()}
              onAsset={(id) => {
                setSelected(id);
                setMode("dfd");
                setTimeout(
                  () =>
                    void flow.current?.fitView({
                      nodes: [{ id }],
                      padding: 0.7,
                      duration: 350,
                    }),
                  180,
                );
              }}
            />
          </Suspense>
        ) : (
          <section className="scenario-page">
            <div className="scenario-intro">
              <span className="eyebrow">PHYSICAL SCENARIO</span>
              <h1>분석 환경 설정</h1>
              <p>
                분석 시간과 공통 RF·ISL 조건을 설정합니다.
                <br />
                장비별 궤도·좌표·송수신 값은 DFD 요소의 물리 설정에서
                편집하세요.
              </p>
              <div className="notice">
                모든 시각은 UTC 기준입니다. 설정을 적용하면 scenario.yaml
                미리보기에 반영됩니다.
              </div>
            </div>
            <div className="scenario-card">
              <SettingsForm
                key={JSON.stringify(view.project.scenario)}
                kind="scenario"
                initial={Object.fromEntries(
                  Object.entries(view.project.scenario).filter(
                    ([key]) => key !== "entities",
                  ),
                )}
                busy={busy}
                onSave={(settings) => command({ type: "scenario", settings })}
              />
            </div>
          </section>
        )}
      </main>
      <footer className="status-bar">
        <span>
          <i className="status-dot" />
          모델 편집 준비됨
        </span>
        <span>
          {errors > 0
            ? `${errors}개 오류`
            : warnings > 0
              ? `${warnings}개 주의`
              : "입력 검증 통과"}
          <span className="status-separator">/</span>RF·ISL 파란선은 계산 결과
          <span className="status-separator">/</span>SatVAL 0.2
        </span>
      </footer>
      {toast && (
        <div className="toast" role="status">
          <Check size={17} />
          {toast}
        </div>
      )}
      <input
        ref={importRef}
        type="file"
        multiple
        accept=".json,.P,.p,.yaml,.yml"
        hidden
        onChange={(e) => void importFiles(e.target.files)}
      />
      {modal && (
        <Modal
          title={
            modal.type === "node"
              ? `${catalog.component_templates[modal.kind]?.label || KINDS[modal.kind]} 추가`
              : modal.type === "flow"
                ? "연결 설정"
                : modal.type === "fact"
                  ? "보안 속성 설정"
                  : modal.type === "open"
                    ? "프로젝트 열기"
                    : modal.type === "new"
                      ? "새 프로젝트"
                      : "모델 내보내기"
          }
          close={() => setModal(null)}
        >
          {error && (
            <div className="modal-error" role="alert">
              {error}
            </div>
          )}
          {modal.type === "node" && (
            <AddNodeForm
              kind={modal.kind}
              title={
                catalog.component_templates[modal.kind]?.label ||
                KINDS[modal.kind]
              }
              initialParent={modal.parent}
              nodes={view.graph.nodes}
              position={modal.position}
              command={command}
              close={() => setModal(null)}
            />
          )}
          {modal.type === "flow" && (
            <FlowForm
              nodes={view.graph.nodes}
              flow={modal.flow}
              initial={modal.initial}
              command={command}
              close={() => setModal(null)}
            />
          )}
          {modal.type === "fact" && (
            <FactForm
              asset={modal.asset}
              statement={modal.statement}
              catalog={catalog}
              command={command}
              close={() => setModal(null)}
            />
          )}
          {modal.type === "open" && (
            <div className="open-content">
              <div className="open-actions">
                <button onClick={() => setModal({ type: "new" })}>
                  <Plus size={17} />새 프로젝트
                </button>
                <button onClick={() => importRef.current?.click()}>
                  <Upload size={17} />
                  파일 가져오기
                </button>
              </div>
              <p className="hint">
                DFD와 속성은 static.P 하나로 열 수 있습니다. 시나리오도
                복원하려면 scenario.yaml과 참조하는 YAML을 함께 선택하세요.
                .satval.json은 프로젝트 전체를 엽니다.
              </p>
              <h3>시작 예제</h3>
              <button
                className="project-row"
                disabled={busy}
                onClick={() => void openProject("/examples/storage_inventory")}
              >
                <div>
                  <strong>지상국 저장소와 로컬 계정</strong>
                  <small>위성 두 대의 보관 자료와 운용 기록 읽기 권한</small>
                </div>
                <ArrowUpRight size={17} />
              </button>
              <button
                className="project-row"
                disabled={busy}
                onClick={() => void openProject("/examples/space_dfd")}
              >
                <span className="example-number">DFD</span>
                <div>
                  <strong>우주시스템 DFD 예제</strong>
                  <small>
                    분석 가능 · RF 침해 → 내부 버스 → OBC 값 변경 · 가상 보안
                    가정 포함
                  </small>
                </div>
                <ArrowUpRight size={17} />
              </button>
              <button
                className="project-row"
                disabled={busy}
                onClick={() => void openProject("/examples/e01")}
              >
                <span className="example-number">01</span>
                <div>
                  <strong>RF 재전송 공격</strong>
                  <small>원본 분석 입력 · 계산된 RF 업링크·다운링크</small>
                </div>
                <ArrowUpRight size={17} />
              </button>
              <button
                className="project-row"
                disabled={busy}
                onClick={() => void openProject("/examples/e02")}
              >
                <span className="example-number">02</span>
                <div>
                  <strong>위성 간 구성요소 연결</strong>
                  <small>원본 분석 입력 · 내부 버스 · 계산된 RF·ISL</small>
                </div>
                <ArrowUpRight size={17} />
              </button>
              <h3>이 PC에 저장된 프로젝트</h3>
              {catalog.saved.length ? (
                catalog.saved.map((p) => (
                  <button
                    className="project-row"
                    key={p.id}
                    disabled={busy}
                    onClick={() => void openProject("/saved/" + p.id, p.id)}
                  >
                    <FileJson size={23} />
                    <div>
                      <strong>{p.name}</strong>
                      <small>
                        {new Date(p.modified * 1000).toLocaleString("ko-KR")}
                      </small>
                    </div>
                    <ArrowUpRight size={17} />
                  </button>
                ))
              ) : (
                <p className="hint">
                  저장된 프로젝트가 없습니다. 상단 ‘저장’ 버튼으로 추가하세요.
                </p>
              )}
            </div>
          )}
          {modal.type === "new" && (
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                const name = new FormData(e.currentTarget).get("name");
                if (canReplace())
                  await run(async () =>
                    replace(await api<View>("/project/new", { name })),
                  );
              }}
            >
              <label>
                프로젝트 이름
                <input
                  name="name"
                  autoFocus
                  defaultValue="새 시스템 모델"
                  required
                />
              </label>
              <div className="modal-actions">
                <button type="button" onClick={() => setModal(null)}>
                  취소
                </button>
                <button className="primary" disabled={busy}>
                  만들기
                </button>
              </div>
            </form>
          )}
          {modal.type === "export" && (
            <div className="export-content">
              <button
                className="export-option"
                onClick={() => {
                  download(
                    new Blob([JSON.stringify(view.project, null, 2)], {
                      type: "application/json",
                    }),
                    "project.satval.json",
                  );
                  notice("프로젝트 파일을 다운로드했습니다.");
                }}
              >
                <FileJson size={25} />
                <div>
                  <strong>프로젝트 파일</strong>
                  <p>DFD 배치, 속성, 시나리오와 목표를 모두 보관합니다.</p>
                  <code>project.satval.json</code>
                </div>
                <Download size={17} />
              </button>
              <button
                className="export-option"
                disabled={busy || errors > 0}
                onClick={() => void exportZip()}
              >
                <Code2 size={25} />
                <div>
                  <strong>분석 입력 패키지</strong>
                  <p>기존 SatVAL 파이프라인에 전달할 입력입니다.</p>
                  <code>static.P + scenario.yaml + 프로젝트 + 변환 보고서</code>
                </div>
                <Download size={17} />
              </button>
              {errors > 0 && (
                <div className="notice warning">
                  검증 오류 {errors}개를 해결하면 분석 입력을 내보낼 수
                  있습니다. 프로젝트 초안은 언제든 다운로드할 수 있습니다.
                </div>
              )}
              {view.conversion.logical_count > 0 && (
                <div className="notice warning">
                  일반 Data flow {view.conversion.logical_count}개도 DFD
                  주석으로 보관합니다. 이 선만으로 분석용 통신 접근 사실을
                  생성하지 않습니다.
                </div>
              )}
              <p className="hint">
                DFD 배치·신뢰 경계·명시한 주석도 static.P 주석에 보관됩니다.
                계산된 RF·ISL은 분석 시 재생성됩니다.
              </p>
            </div>
          )}
        </Modal>
      )}
    </div>
  );
}
