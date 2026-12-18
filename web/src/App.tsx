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
  missing_goal: "No attack goal has been selected.",
  missing_entry: "Select an attack Entry.",
  attacker_count: "Add one physical attacker.",
  satellite_count: "Add at least one physical satellite.",
  missing_tle: "Enter both satellite TLE lines.",
  time_order: "The end time must follow the start time.",
  frequency_reference:
    "Register the equipment frequency name in the scenario frequency list.",
  design_flow: "A design flow alone does not generate a communication-reachability fact in static.P.",
  diagram_only_node: "This DFD element needs analysis properties or a parent asset.",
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
      setPhysicalStatus("RF and ISL calculation requires scenario settings.");
      return;
    }
    setPhysicalStatus("RF·ISL Calculating…");
    const snapshot = view;
    const timer = setTimeout(() => {
      api<Dict>("/project/physical", { project: snapshot.project })
        .then((result) => {
          if (live && current.current?.physical_key === result.fingerprint) {
            setPhysical(result);
            setPhysicalStatus(`Calculated ${result.flows.length} RF and ISL flows`);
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
            notice("Restored the work from this browser.");
          } catch {
            initial = await api<View>("/examples/space_dfd");
            notice("Could not restore the draft; opened an example.");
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
        "Browser storage is full. Save locally or download the project.",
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
      notice("Saved the project on this computer.");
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
    confirm("The current work has not been saved locally. Open another model?");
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
          ? "Opened static.P. Also open scenario.yaml to restore the analysis scenario."
          : "Imported the file.",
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
      notice("Downloaded the analysis-input ZIP.");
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
      label: "New trust boundary",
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
            ? "Could not open the editor."
            : "Loading the system model…"}
        </p>
        {error && <p className="form-error">{error}</p>}
        {bootFailed && (
          <button onClick={() => location.reload()}>Try again</button>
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
            DFD model
          </button>
          <button
            className={mode === "scenario" ? "active" : ""}
            onClick={() => setMode("scenario")}
          >
            <Settings2 size={16} />
            Scenario settings
          </button>
          <button
            className={mode === "analysis" ? "active" : ""}
            onClick={() => setMode("analysis")}
          >
            <Shield size={16} />
            Threat analysis
          </button>
        </nav>
        <div className="local-badge">
          <i />
          Local workspace
        </div>
      </header>
      <div className="project-toolbar">
        <div className="project-identity">
          <span className="project-icon">
            <Workflow size={21} />
          </span>
          <div>
            <input
              aria-label="Project name"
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
                ? "Applying changes…"
                : dirty
                  ? "Unsaved changes"
                  : "Saved locally"}
              <i className={dirty ? "unsaved" : "saved"} />
            </span>
          </div>
        </div>
        <div className="toolbar-actions">
          <button onClick={() => void openDialog()} disabled={busy}>
            <FolderOpen size={16} />
            Open
          </button>
          <button onClick={() => void save()} disabled={busy}>
            <Save size={16} />
            Save
          </button>
          <button
            className="primary"
            onClick={() => setModal({ type: "export" })}
            disabled={busy}
          >
            <Download size={16} />
            Export
            <ChevronDown size={13} />
          </button>
        </div>
      </div>
      {error && (
        <div className="error-banner" role="alert">
          <CircleAlert size={17} />
          <span>{error}</span>
          <button aria-label="Close error" onClick={() => setError("")}>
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
                Element library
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
                    Model elements <b>{view.graph.nodes.length}</b>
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
                  <span className="canvas-title">System diagram</span>
                  <span className="count">
                    {view.graph.nodes.length} elements · {view.graph.flows.length} edited flows ·{" "}
                    {
                      displayed!.graph.flows.filter(
                        (f) => f.origin === "computed",
                      ).length
                    }
                    calculated flows
                  </span>
                </div>
                <div className="canvas-tools">
                  <button
                    className="icon-button"
                    aria-label="Undo"
                    title="Undo · Ctrl+Z"
                    disabled={!history.past.length || busy}
                    onClick={undo}
                  >
                    <Undo2 size={17} />
                  </button>
                  <button
                    className="icon-button"
                    aria-label="Redo"
                    title="Redo · Ctrl+Shift+Z"
                    disabled={!history.future.length || busy}
                    onClick={redo}
                  >
                    <Redo2 size={17} />
                  </button>
                  <span className="tool-separator" />
                  <button
                    className="small"
                    title="Select source and destination elements from the list to connect them, or drag a connection handle. Physical RF and ISL links are calculated from the scenario."
                    disabled={!view.graph.nodes.length || busy}
                    onClick={() => setModal({ type: "flow" })}
                  >
                    <Link2 size={14} />
                    Add connection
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
                  Show calculated RF and ISL
                </label>
                <span>{physicalStatus}</span>
                <span className="hint">
                  Gray solid: design flow · gray dashed: excluded annotation · teal solid:
                  Calculated RF and ISL
                </span>
              </div>
              {physical?.fingerprint === view.physical_key &&
                physical.unmapped_links?.length > 0 && (
                  <details className="physical-notices">
                    <summary>
                      RF/ISL links with unspecified endpoints: {physical.unmapped_links.length}
                    </summary>
                    <p>
                      These assets can communicate, but their terminal elements have not been selected. Place the relevant
                      communications elements in their areas to display the connection.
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
                              ? "RF uplink"
                              : "RF downlink"}
                        </span>
                        {link.missing_hosts.map((id: string) => (
                          <button
                            className="small"
                            key={id}
                            onClick={() => setSelected(id)}
                          >
                            {view.graph.nodes.find((n) => n.id === id)?.label ||
                              id}
                            : {link.kind.toUpperCase()} terminal not specified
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
                      ["validation", "Input validation"],
                      ["conversion", "DFD ↔ analysis input"],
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
                      expanded ? "Collapse validation panel" : "Expand validation panel"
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
                            Validation passed. You can export the analysis inputs.
                            analysis.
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
                                {issue.severity === "error" ? "Error" : "Warning"}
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
              <div className="analysis-page">Loading the analysis screen…</div>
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
              <h1>Analysis environment settings</h1>
              <p>
                Set the analysis period and common RF/ISL conditions.
                <br />
                Edit each device's orbit, coordinates, and radio values in its DFD physical properties.
                Edit the values.
              </p>
              <div className="notice">
                All times use UTC. Applying these settings updates scenario.yaml
                and its preview.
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
          Model ready for editing
        </span>
        <span>
          {errors > 0
            ? `${errors}errors`
            : warnings > 0
              ? `${warnings}warnings`
              : "Input validation passed"}
          <span className="status-separator">/</span>Blue RF/ISL lines show calculated results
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
              ? `${catalog.component_templates[modal.kind]?.label || KINDS[modal.kind]} Add`
              : modal.type === "flow"
                ? "Connection settings"
                : modal.type === "fact"
                  ? "Security properties"
                  : modal.type === "open"
                    ? "Open project"
                    : modal.type === "new"
                      ? "New project"
                      : "Export model"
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
                  <Plus size={17} />New project
                </button>
                <button onClick={() => importRef.current?.click()}>
                  <Upload size={17} />
                  Import files
                </button>
              </div>
              <p className="hint">
                DFD and properties can be restored from one static.P. To restore the scenario as well,
                select scenario.yaml and its referenced YAML files.
                A .satval.json file opens the entire project.
              </p>
              <h3>Starter examples</h3>
              <button
                className="project-row"
                disabled={busy}
                onClick={() => void openProject("/examples/storage_inventory")}
              >
                <div>
                  <strong>Ground-station storage and local account</strong>
                  <small>Read permission for stored data and operating records from two satellites</small>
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
                  <strong>Space-system DFD example</strong>
                  <small>
                    Analyzable · RF compromise → internal bus → OBC value change · hypothetical security
                    assumptions included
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
                  <strong>RF replay attack</strong>
                  <small>Original analysis inputs · calculated RF uplink and downlink</small>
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
                  <strong>Cross-satellite component connection</strong>
                  <small>Original inputs · internal bus · calculated RF and ISL</small>
                </div>
                <ArrowUpRight size={17} />
              </button>
              <h3>Projects saved on this computer</h3>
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
                        {new Date(p.modified * 1000).toLocaleString("en-US")}
                      </small>
                    </div>
                    <ArrowUpRight size={17} />
                  </button>
                ))
              ) : (
                <p className="hint">
                  No projects are saved. Use Save at the top to add one.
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
                Project name
                <input
                  name="name"
                  autoFocus
                  defaultValue="New system model"
                  required
                />
              </label>
              <div className="modal-actions">
                <button type="button" onClick={() => setModal(null)}>
                  Cancel
                </button>
                <button className="primary" disabled={busy}>
                  Create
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
                  notice("Downloaded the project file.");
                }}
              >
                <FileJson size={25} />
                <div>
                  <strong>Project file</strong>
                  <p>Preserves DFD layout, properties, scenario, and goals.</p>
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
                  <strong>Analysis-input package</strong>
                  <p>Inputs for the original SatVAL pipeline.</p>
                  <code>static.P + scenario.yaml + project + conversion report</code>
                </div>
                <Download size={17} />
              </button>
              {errors > 0 && (
                <div className="notice warning">
                  Validation errors {errors} must be resolved before analysis inputs can be exported
                  . You can download a project draft at any time.
                </div>
              )}
              {view.conversion.logical_count > 0 && (
                <div className="notice warning">
                  The {view.conversion.logical_count} generic data flows are stored as
                  DFD annotations. The lines alone do not create communication access
                  facts for analysis.
                </div>
              )}
              <p className="hint">
                DFD layout, trust boundaries, and explicit annotations are stored in static.P comments.
                Calculated RF/ISL links are regenerated during analysis.
              </p>
            </div>
          )}
        </Modal>
      )}
    </div>
  );
}
