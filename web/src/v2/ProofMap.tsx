import { useMemo, useState } from "react";
import Canvas from "../Canvas";
import type { View } from "../types";
import type { Vertex } from "./proofLabels";
import { indexDfdEvidence } from "./proofDfd";

export function ProofMap({ diagram, leaves, title, inspect, names, entryId, targetId }: {
  diagram: View["graph"];
  leaves?: Vertex[];
  title?: (id: number) => string;
  inspect?: (id: number) => void;
  names: Record<string, string>;
  entryId: string;
  targetId: string;
}) {
  const [selected, select] = useState<string | null>(null);
  const view = useMemo(() => ({ graph: diagram }), [diagram]);
  const refs = useMemo(() => indexDfdEvidence(leaves || [],
    new Set(diagram.nodes.map(n => n.id)), diagram.flows), [diagram, leaves]);
  const usedFlows = diagram.flows.filter(f => refs.has(f.id));
  const highlight = useMemo(() => leaves ? {
    nodeIds: diagram.nodes.filter(n => refs.has(n.id)).map(n => n.id),
    flowIds: diagram.flows.filter(f => refs.has(f.id)).map(f => f.id),
    focusedNodeIds: [], focusedFlowIds: [], steps: {},
  } : undefined, [diagram, refs, leaves]);
  const edge = diagram.flows.find(f => f.id === selected);
  const node = diagram.nodes.find(n => n.id === selected);
  const label = (id: string) => names[id] || id;
  return <div className="proof-explorer proof-map">
    <div className="surface proof-map-surface"><Canvas view={view} selected={selected} select={select}
      busy={false} readOnly perimeterPorts showIds={false} highlight={highlight} loadKey={0} command={async () => false}
      connect={() => {}} ready={() => {}} ariaLabel={leaves ? "DFD showing goal evidence" : "Example system DFD"} /></div>
    <aside className="proof-inspector" aria-label="Selected DFD item">
      <h3>{selected ? label(selected) : leaves ? "Flows used in the goal proof" : "System data flows"}</h3>
      {selected && <p>{edge ? label(edge.source) + " → " + label(edge.target) :
        node?.entry ? "Selected entry element" : node?.target ? "Selected target element" : "DFD element"}</p>}
      {leaves && !selected && <p>Flows used in the proof appear in bold teal; other design flows appear in gray. Evidence for alternative paths is shown together.</p>}
      {!selected && <>
        <p className="proof-origin">Entry element · {label(entryId)}<br/>Target element · {label(targetId)}</p>
        <h4>{leaves ? "Flows in the proof" : "Data flows"} · {leaves ? usedFlows.length : diagram.flows.length}</h4>
        <ul>{(leaves ? usedFlows : diagram.flows).map(f => <li key={f.id}><button type="button" onClick={() => select(f.id)}>
          <small>{label(f.source)} → {label(f.target)}</small>{label(f.id)}</button></li>)}</ul>
      </>}
      {selected && <>
        {leaves && <><h4>Calculated evidence for this item</h4>
          {refs.has(selected) ? <ul>{refs.get(selected)!.map(id => <li key={id}><button type="button"
            onClick={() => inspect?.(id)}>{title?.(id)}</button></li>)}</ul> :
            <p>No proof of this goal references this item.</p>}</>}
        <button type="button" className="ctl proof-all-flows" onClick={() => select(null)}>Back to flow list</button>
      </>}
    </aside>
  </div>;
}
