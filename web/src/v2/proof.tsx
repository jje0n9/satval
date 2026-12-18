import { createRoot, type Root } from "react-dom/client";
import { useRef, useState } from "react";
import { Background, Controls, MarkerType, ReactFlow, type ReactFlowInstance } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { entryEvidenceNodes, goalEvidence, proofDisplayGraph } from "../analysisGraph";
import { factOrigin, factTitle, type Scope, type Vertex } from "./proofLabels";
import { ProofMap } from "./ProofMap";
import { PriorityReview, type PriorityReviewData } from "./PriorityReview";
import type { View } from "../types";

type Proof = {
  goal_id: number;
  nodes: Vertex[];
  edges: { from: number; to: number }[];
};
let mounted: Root | undefined;
export function unmountProof() {
  mounted?.unmount();
  mounted = undefined;
}
const tabs = {logic: "Logic graph", dfd: "DFD path", priority: "Path priority"} as const;
type ProofTab = keyof typeof tabs;
const tabOrder: ProofTab[] = ["logic", "dfd", "priority"];
export function renderProof(container: HTMLElement, proof: Proof, scope: Scope, diagram: View["graph"], priority?: PriorityReviewData) {
  unmountProof();
  mounted = createRoot(container);
  mounted.render(<ProofExplorer proof={proof} scope={scope} diagram={diagram} priority={priority} />);
}
export function ProofExplorer({ proof, scope, diagram, priority, initialTab = "logic" }: {
  proof: Proof; scope: Scope; diagram: View["graph"]; priority?: PriorityReviewData; initialTab?: ProofTab;
}) {
  const availableTabs: ProofTab[] = priority ? tabOrder : ["logic", "dfd"];
  const rows = proof.nodes.map((n) => ({ ...n, type: n.kind }));
  const entries = new Set(entryEvidenceNodes(rows, scope.entryId));
  const evidence = goalEvidence(rows, proof.edges, proof.goal_id, [...entries]);
  const supports = new Set(evidence.nodes.map(n => n.id));
  const leaves = proof.nodes.filter(n => n.kind === "LEAF" && supports.has(n.id));
  const frames = new Set(rows.filter((n) => scope.frameFlow && n.type === "LEAF" && n.frame_flow === scope.frameFlow).map((n) => n.id));
  const fromFrame = frames.size ? goalEvidence(rows, proof.edges, proof.goal_id, [...frames]).fromEntry : new Set<number>();
  const graph = proofDisplayGraph(evidence.nodes, evidence.edges);
  const linked = evidence.fromEntry.has(proof.goal_id);
  const byId = new Map(proof.nodes.map(v => [v.id, v]));
  const premises = new Map<number, number[]>(), consumers = new Map<number, number[]>();
  for (const { source, target } of graph.edges) {
    if (!premises.has(target)) premises.set(target, []);
    if (!consumers.has(source)) consumers.set(source, []);
    premises.get(target)!.push(source);
    consumers.get(source)!.push(target);
  }
  const title = (id: number) => id === proof.goal_id
    ? scope.targetName + " · " + scope.goalTitle : factTitle(byId.get(id)!, scope);
  function relation(id: number) {
    const v = byId.get(id)!;
    const count = premises.get(id)?.length || 0;
    if (v.kind === "LEAF") return entries.has(id) ?
      (v.predicate === "link" ? "Attacker link reaching the entry element" : "Selected entry element") : factOrigin(v);
    if (v.kind === "AND") return (v.sparta_id ? "SPARTA technique" : "Helper · verify prerequisite") +
      (count > 1 ? " · AND " + count : " · prerequisites " + count);
    const role = id === proof.goal_id ? "Selected goal" : "Derived state";
    return role + (count > 1 ? " · OR " + count : "");
  }
  const nodes = graph.nodes.map((n) => ({
    id: String(n.id),
    position: n.position,
    className: ["v2proof-" + n.type.toLowerCase(), n.id === proof.goal_id ? "proof-goal" : "",
      evidence.fromEntry.has(n.id) ? "proof-linked" : "", frames.has(n.id) ? "proof-frame-leaf" : ""].join(" "),
    data: {
      label: <><small>{relation(n.id)}</small><strong>{title(n.id)}</strong></>,
    },
    sourcePosition: "right" as import("@xyflow/react").Position,
    targetPosition: "left" as import("@xyflow/react").Position,
  }));
  const edges = graph.edges.map((e) => {
    const onBranch = evidence.fromEntry.has(e.source) && evidence.fromEntry.has(e.target);
    const frameBranch = fromFrame.has(e.source) && fromFrame.has(e.target);
    return {
      id: e.source + "-" + e.target, source: String(e.source), target: String(e.target),
      className: [onBranch ? "proof-linked-edge" : "", frameBranch ? "proof-frame-edge" : ""].join(" "),
      style: frameBranch && !onBranch ? { stroke: "#8452ad", strokeWidth: 3, strokeDasharray: "6 4" }
        : onBranch ? { stroke: "#08746f", strokeWidth: 3 } : undefined,
      markerEnd: { type: MarkerType.ArrowClosed, color: onBranch ? "#08746f" : frameBranch ? "#8452ad" : undefined },
    };
  });
  function Diagram() {
    const [tab, setTab] = useState<ProofTab>(initialTab === "priority" && !priority ? "logic" : initialTab);
    const [dfdFocus, setDfdFocus] = useState<number | null>(null);
    const [selectedId, setSelected] = useState(proof.goal_id);
    const [edgeSource, setEdgeSource] = useState<number | null>(null);
    const flow = useRef<ReactFlowInstance<(typeof nodes)[number], (typeof edges)[number]> | null>(null);
    const selected = byId.get(selectedId)!;
    const before = premises.get(selectedId) || [], after = consumers.get(selectedId) || [];
    function inspect(id: number, focus = false, from: number | null = null) {
      setSelected(id);
      setEdgeSource(from);
      if (focus && flow.current) {
        void flow.current.fitView({ nodes: [{ id: String(id) }], minZoom: 0.95, maxZoom: 0.95, duration: 220 });
      }
    }
    function neighbors(heading: string, ids: number[]) {
      return ids.length > 0 && <section><h4>{heading}</h4><ul>{ids.map(id =>
        <li key={id}><button type="button" onClick={() => inspect(id, true)}>
          <small>{relation(id)}</small>{title(id)}</button></li>)}</ul></section>;
    }
    return <section className="proof-panel">
      <div className="proof-tabs" role="tablist" aria-label="Attack graph views">
        {availableTabs.map(key => <button key={key} type="button" role="tab"
          id={"proof-tab-" + key} aria-selected={tab === key} aria-controls="proof-view-panel"
          tabIndex={tab === key ? 0 : -1} onClick={() => setTab(key)}
          onKeyDown={e => {
            if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(e.key)) return;
            e.preventDefault();
            const next = e.key === "Home" ? "logic" : e.key === "End" ? availableTabs[availableTabs.length - 1] :
              availableTabs[(availableTabs.indexOf(tab) + (e.key === "ArrowRight" ? 1 : -1) + availableTabs.length) % availableTabs.length];
            setTab(next);
            document.getElementById("proof-tab-" + next)?.focus();
          }}>{tabs[key]}</button>)}
      </div>
      <div role="tabpanel" id="proof-view-panel" aria-labelledby={"proof-tab-" + tab}>
      <div hidden={tab !== "priority"}><PriorityReview report={priority}/></div>
      {tab === "priority" ? null : tab === "dfd" ? <>
        {dfdFocus !== null && <div className="mapbar"><strong>Selected evidence · {title(dfdFocus)}</strong>
          <button type="button" className="ctl" onClick={() => setDfdFocus(null)}>Show full goal</button></div>}
        <ProofMap key={dfdFocus ?? "all"} diagram={diagram}
        leaves={dfdFocus === null ? leaves : goalEvidence(rows, evidence.edges, dfdFocus, []).nodes.map(n => byId.get(n.id)!).filter(n => n.kind === "LEAF")} title={title}
        names={scope.names} entryId={scope.entryId} targetId={scope.targetId}
        inspect={id => { inspect(id); setTab("logic"); }} /></> : <>
      <p className="proof-verdict" data-entry-linked={linked}>
        <strong>{linked ? "Entry connected to goal" : "Goal derived · no connection from the selected entry"}</strong>
        <span>{linked && fromFrame.has(proof.goal_id)
          ? "Solid bold lines show evidence from the entry. Purple dashed lines show uplink-frame evidence until it joins that path."
          : linked
          ? scope.entryName + "-to-goal evidence is shown with bold lines. Other required prerequisites also appear in the graph."
          : "MulVAL derived the goal, but its proof does not include the entry fact for " + scope.entryName + "."}</span>
      </p>
      <p className="proof-reading">Follow the arrows to see which conclusions use each prerequisite. AND requires all prerequisites; OR shows alternative ways to derive the same result.</p>
      <div className="proof-explorer"><div className="proof-canvas" aria-label="Goal derivation evidence"><ReactFlow
      nodes={nodes.map(n => ({ ...n, className: n.className + (Number(n.id) === selectedId ? " proof-active" : "") }))}
      edges={edges}
      fitView
      fitViewOptions={{ padding: 0.12 }}
      minZoom={0.03}
      maxZoom={2.5}
      nodesDraggable={false}
      nodesConnectable={false}
      onInit={instance => { flow.current = instance; }}
      onNodeClick={(_, n) => inspect(Number(n.id))}
      onEdgeClick={(_, e) => inspect(Number(e.target), false, Number(e.source))}
    >
      <Background />
      <Controls showInteractive={false} />
    </ReactFlow></div>
    <aside className="proof-inspector" data-proof-detail aria-label="Selected node's prerequisites and results">
      <header aria-live="polite"><small>{relation(selectedId)}</small><h3>{title(selectedId)}</h3></header>
      <button type="button" className="ctl" onClick={() => {
        setDfdFocus(selectedId === proof.goal_id ? null : selectedId); setTab("dfd");
      }}>View this evidence in the DFD</button>
      {edgeSource !== null && <p className="proof-edge-note">Selected edge · {title(edgeSource)} → {title(selectedId)}</p>}
      {neighbors(selected.kind === "AND"
        ? (before.length > 1 ? "Required prerequisites (AND) · " + before.length + " all" : "Required prerequisite")
        : (before.length > 1 ? "Alternative paths (OR) · " + before.length + ", choose one" : "Rules deriving this state"), before)}
      {neighbors(selected.kind === "AND" ? "Results derived by this rule" : "Rules using this fact", after)}
      {selected.rule_number != null && <p className="proof-origin">rule {selected.rule_number} · {selected.label}</p>}
      {selected.sources?.length ? <p className="proof-origin">Input source · {selected.sources.map(s => s === "dfd_only_link" ? "DFD flow assumption (contact not calculated)" : s).join(", ")}</p> : null}
    </aside></div></>}
    </div>
    </section>;
  }
  return <Diagram />;
}
