import { useEffect, useMemo, useRef, useState } from "react";
import type { ReactFlowInstance } from "@xyflow/react";
import { X, Focus, Maximize, Route } from "lucide-react";
import Canvas from "./Canvas";
import { displayFlows } from "./physicalFlows";
import type { Dict, Flow, View } from "./types";

const TITLES: Record<string, string> = {
  canUseRFTransmitter: "Attacker transmitter acquired",
  canUseRFReceiver: "Attacker receiver acquired",
  reconRFLinkInfo: "RF link information acquired",
  reconCommandingInfo: "Command information acquired",
  activeScanRF: "Active RF scan",
  rogueGroundAccess: "Unauthorized ground-station access",
  spoofRF: "RF command spoofing",
  netAccess: "Service access",
  execCode: "Code execution",
  spoofInternal: "Internal-bus message spoofing",
  operationAccess: "Operational permission acquired",
  modifyOnBoardValues: "Onboard value changed",
  replayCmd: "Command replay",
  lateralMovementComp: "Movement between components",
  crosslinkHopComp: "Cross-satellite link movement",
};
const title = (label: string) =>
  TITLES[label.split("(")[0]] || label.split("(")[0];
const noCommand = async () => false;
const noConnect = () => {};

export default function DfdPathWindow({
  path,
  rank,
  createdAt,
  onClose,
}: {
  path: Dict;
  rank: number;
  createdAt: string;
  onClose: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const evidencePanel = useRef<HTMLElement>(null);
  const [opened, setOpened] = useState(false);
  const instance = useRef<ReactFlowInstance | null>(null);
  const [stepId, setStepId] = useState<number | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const dfd = path.dfd;
  const steps: Dict[] = dfd.steps;
  const step = steps.find((s) => s.id === stepId);
  const view = useMemo<Pick<View, "graph">>(
    () => ({
      graph: {
        ...dfd.graph,
        flows: displayFlows(
          dfd.graph.flows.filter((f: Flow) => f.origin !== "computed"),
          dfd.graph.flows.filter((f: Flow) => f.origin === "computed"),
          dfd.flow_metadata,
        ),
      },
    }),
    [dfd],
  );
  const displayIds = (ids: string[]) =>
    view.graph.flows
      .filter(
        (f) =>
          ids.includes(f.id) || (f.computed_id && ids.includes(f.computed_id)),
      )
      .map((f) => f.id);
  const flow = view.graph.flows.find((f) => f.id === selected);
  const asset = view.graph.nodes.find((n) => n.id === selected);
  const related = selected
    ? steps.filter(
        (s) =>
          s.node_ids.includes(selected) ||
          displayIds(s.flow_ids).includes(selected),
      )
    : [];
  const highlight = useMemo(() => {
    const badges: Record<string, number[]> = {};
    steps.forEach((s, i) =>
      s.node_ids.forEach((id: string) => (badges[id] ||= []).push(i + 1)),
    );
    return {
      nodeIds: dfd.node_ids,
      flowIds: displayIds(dfd.flow_ids),
      focusedNodeIds:
        step?.node_ids ||
        (asset ? [asset.id] : flow ? [flow.source, flow.target] : []),
      focusedFlowIds: step ? displayIds(step.flow_ids) : flow ? [flow.id] : [],
      steps: badges,
    };
  }, [dfd, view, step, selected]);
  const flowEvidence: Dict[] = flow
    ? dfd.flow_evidence[flow.computed_id || flow.id] || []
    : [];
  useEffect(() => {
    const element = dialog.current!;
    element.showModal();
    setOpened(true);
    return () => element.close();
  }, []);
  useEffect(() => {
    evidencePanel.current?.scrollIntoView({ block: "nearest" });
  }, [stepId, selected]);
  const select = (id: string | null) => {
    setSelected(id);
    setStepId(null);
  };
  const fit = (onlyPath: boolean) => {
    const ids = onlyPath
      ? view.graph.nodes
          .filter((n) => !n.container && dfd.node_ids.includes(n.id))
          .map((n) => ({ id: n.id }))
      : undefined;
    void instance.current?.fitView({
      nodes: ids?.length ? ids : undefined,
      padding: 0.2,
      maxZoom: 1.2,
      duration: 250,
    });
  };
  return (
    <dialog
      ref={dialog}
      className="dfd-path-dialog"
      aria-labelledby="dfd-path-title"
      onCancel={onClose}
    >
      <header className="dfd-path-header">
        <div>
          <span className="eyebrow">ATTACK PATH ON DFD</span>
          <h2 id="dfd-path-title">path {rank} · View in DFD</h2>
          <p>
            {dfd.project_name} · model at analysis time{" "}
            {new Date(createdAt).toLocaleString("en-US")}
          </p>
        </div>
        <button onClick={onClose} aria-label="Close DFD path window">
          <X size={20} />
        </button>
      </header>
      <div className="dfd-path-toolbar">
        <div className="dfd-path-legend">
          <span>
            <i className="used" />
            Elements and flows used by the path
          </span>
          <span>
            <i className="focused" />
            Selected step or item
          </span>
          <span>
            <i />Other DFD elements
          </span>
        </div>
        <div>
          <button onClick={() => fit(true)}>
            <Focus size={15} />
            Fit to path
          </button>
          <button onClick={() => fit(false)}>
            <Maximize size={15} />
            Full DFD
          </button>
        </div>
      </div>
      <div className="dfd-path-body">
        {opened && (
          <Canvas
            view={view}
            command={noCommand}
            selected={selected}
            select={select}
            connect={noConnect}
            ready={(i) => {
              instance.current = i;
            }}
            loadKey={0}
            busy={false}
            readOnly
            highlight={highlight}
          />
        )}
        <aside className="dfd-path-sidebar" aria-label="DFD path steps and evidence">
          <h3>
            <Route size={17} /> Path steps
          </h3>
          <p className="hint">
            Numbers follow proof dependencies; they do not guarantee the actual chronological order
            or success of an attack.
          </p>
          <button
            className="dfd-path-reset"
            onClick={() => {
              setStepId(null);
              setSelected(null);
            }}
          >
            Highlight full path
          </button>
          <div className="dfd-path-step-list">
            {steps.map((s, index) => (
              <button
                key={s.id}
                className={s.id === stepId ? "active" : ""}
                onClick={() => {
                  setStepId(s.id);
                  setSelected(null);
                }}
                aria-pressed={s.id === stepId}
              >
                <b>{index + 1}</b>
                <span>
                  <strong>{title(s.label)}</strong>
                  <small>{s.techniques.join(" · ") || "Required condition"}</small>
                </span>
              </button>
            ))}
          </div>
          {step && (
            <section
              ref={evidencePanel}
              className="dfd-path-evidence"
              aria-label="Selected step evidence"
            >
              <h3>{title(step.label)}</h3>
              <code>{step.label}</code>
              <p>
                {step.node_ids
                  .map(
                    (id: string) =>
                      view.graph.nodes.find((n) => n.id === id)?.label || id,
                  )
                  .join(" · ")}
              </p>
              {!!step.depends_on.length && (
                <p>
                  Prerequisite steps:{" "}
                  {step.depends_on
                    .map(
                      (id: number) => steps.findIndex((s) => s.id === id) + 1,
                    )
                    .join(", ")}
                </p>
              )}
              <h4>Required conditions</h4>
              <ul>
                {step.prerequisites.map((n: Dict) => (
                  <li key={n.id}>
                    <code>{n.label}</code>
                    <small>
                      {n.type === "LEAF" ? "Input fact" : "Derived by rule"}
                    </small>
                  </li>
                ))}
              </ul>
              <details>
                <summary>Applied rule</summary>
                {step.rules.map((r: string) => (
                  <code key={r}>{r}</code>
                ))}
              </details>
            </section>
          )}
          {selected && (
            <section
              ref={evidencePanel}
              className="dfd-path-evidence"
              aria-label="Selected DFD element evidence"
            >
              <h3>{asset?.label || flow?.label || selected}</h3>
              {!!flow && (
                <p>
                  {flow.source} → {flow.target}
                </p>
              )}
              {flowEvidence.map((n) => (
                <code key={n.id}>{n.label}</code>
              ))}
              {related.length ? (
                <>
                  <h4>Related steps</h4>
                  {related.map((s) => (
                    <button
                      key={s.id}
                      onClick={() => {
                        setStepId(s.id);
                        setSelected(null);
                      }}
                    >
                      {steps.indexOf(s) + 1}. {title(s.label)}
                    </button>
                  ))}
                </>
              ) : (
                <p className="hint">
                  No technique step is linked to this element. Not all
                  DFD flows are used in the selected attack path.
                </p>
              )}
            </section>
          )}
          {!step && !selected && (
            <p className="hint">
              Select a step to highlight its location in orange. Select a DFD element or
              flow to inspect related evidence.
            </p>
          )}
          {!!dfd.unmapped_connections.length && (
            <details className="dfd-path-evidence">
              <summary>
                Evidence not mapped to a DFD flow {dfd.unmapped_connections.length}
                items
              </summary>
              <p className="hint">
                No line was added because a terminal or connection could not be identified.
              </p>
              {dfd.unmapped_connections.map((s: string) => (
                <code key={s}>{s}</code>
              ))}
            </details>
          )}
        </aside>
      </div>
      <footer className="dfd-path-footer">
        This path is derived from the analysis assumptions. Lines follow data-flow direction;
        it does not confirm that an attack succeeded.
      </footer>
    </dialog>
  );
}
