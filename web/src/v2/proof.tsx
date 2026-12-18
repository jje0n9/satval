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
const tabs = {logic: "논리 그래프", dfd: "DFD 경로", priority: "경로 우선순위"} as const;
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
      (v.predicate === "link" ? "시작 요소에 도달하는 공격자 링크" : "선택한 시작 요소") : factOrigin(v);
    if (v.kind === "AND") return (v.sparta_id ? "SPARTA 기법" : "Helper · 조건 확인") +
      (count > 1 ? " · AND " + count : " · 전제 " + count);
    const role = id === proof.goal_id ? "선택한 목표" : "도출된 상태";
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
      <div className="proof-tabs" role="tablist" aria-label="공격 그래프 보기">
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
        {dfdFocus !== null && <div className="mapbar"><strong>선택한 근거 · {title(dfdFocus)}</strong>
          <button type="button" className="ctl" onClick={() => setDfdFocus(null)}>전체 목표 보기</button></div>}
        <ProofMap key={dfdFocus ?? "all"} diagram={diagram}
        leaves={dfdFocus === null ? leaves : goalEvidence(rows, evidence.edges, dfdFocus, []).nodes.map(n => byId.get(n.id)!).filter(n => n.kind === "LEAF")} title={title}
        names={scope.names} entryId={scope.entryId} targetId={scope.targetId}
        inspect={id => { inspect(id); setTab("logic"); }} /></> : <>
      <p className="proof-verdict" data-entry-linked={linked}>
        <strong>{linked ? "시작 요소에서 목표까지 연결됨" : "목표 도출 · 선택한 시작 요소 연결 없음"}</strong>
        <span>{linked && fromFrame.has(proof.goal_id)
          ? "굵은 실선은 시작 요소의 근거를, 보라색 점선은 상향 프레임의 근거가 그 경로와 만나기까지를 표시합니다."
          : linked
          ? scope.entryName + "에서 목표로 이어지는 근거를 굵은 선으로 표시합니다. 함께 필요한 다른 전제도 그래프에 표시됩니다."
          : "MulVAL은 목표를 도출했지만, 그 근거에는 " + scope.entryName + "의 시작 사실이 없습니다."}</span>
      </p>
      <p className="proof-reading">화살표를 따라가면 전제가 어떤 결론에 쓰이는지 볼 수 있습니다. AND는 전제가 모두 필요한 경우이고, OR는 같은 결과를 도출한 여러 경로 중 하나를 뜻합니다.</p>
      <div className="proof-explorer"><div className="proof-canvas" aria-label="목표 도출 근거"><ReactFlow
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
    <aside className="proof-inspector" data-proof-detail aria-label="선택한 노드의 전제와 결과">
      <header aria-live="polite"><small>{relation(selectedId)}</small><h3>{title(selectedId)}</h3></header>
      <button type="button" className="ctl" onClick={() => {
        setDfdFocus(selectedId === proof.goal_id ? null : selectedId); setTab("dfd");
      }}>이 근거를 DFD에서 보기</button>
      {edgeSource !== null && <p className="proof-edge-note">선택한 연결 · {title(edgeSource)} → {title(selectedId)}</p>}
      {neighbors(selected.kind === "AND"
        ? (before.length > 1 ? "함께 필요한 전제 (AND) · " + before.length + "개 모두" : "필요한 전제")
        : (before.length > 1 ? "대안 경로 (OR) · " + before.length + "개 중 하나" : "이 상태를 도출한 규칙"), before)}
      {neighbors(selected.kind === "AND" ? "이 규칙으로 도출되는 결과" : "이 사실을 전제로 쓰는 규칙", after)}
      {selected.rule_number != null && <p className="proof-origin">규칙 {selected.rule_number} · {selected.label}</p>}
      {selected.sources?.length ? <p className="proof-origin">입력 출처 · {selected.sources.map(s => s === "dfd_only_link" ? "DFD 흐름 가정 (접촉 미계산)" : s).join(", ")}</p> : null}
    </aside></div></>}
    </div>
    </section>;
  }
  return <Diagram />;
}
