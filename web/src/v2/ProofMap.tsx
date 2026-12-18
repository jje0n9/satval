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
      connect={() => {}} ready={() => {}} ariaLabel={leaves ? "목표 도출 근거를 표시한 DFD" : "예시 시스템 DFD"} /></div>
    <aside className="proof-inspector" aria-label="DFD 선택 항목">
      <h3>{selected ? label(selected) : leaves ? "목표 도출에 쓰인 흐름" : "시스템 데이터 흐름"}</h3>
      {selected && <p>{edge ? label(edge.source) + " → " + label(edge.target) :
        node?.entry ? "선택한 시작 요소" : node?.target ? "선택한 목표 요소" : "DFD 요소"}</p>}
      {leaves && !selected && <p>계산 근거에 포함된 흐름은 굵은 청록색, 그 밖의 설계 흐름은 회색으로 표시합니다. 여러 대안이 있으면 각 대안의 근거를 함께 표시합니다.</p>}
      {!selected && <>
        <p className="proof-origin">시작 요소 · {label(entryId)}<br/>목표 요소 · {label(targetId)}</p>
        <h4>{leaves ? "근거에 포함된 흐름" : "데이터 흐름"} · {leaves ? usedFlows.length : diagram.flows.length}개</h4>
        <ul>{(leaves ? usedFlows : diagram.flows).map(f => <li key={f.id}><button type="button" onClick={() => select(f.id)}>
          <small>{label(f.source)} → {label(f.target)}</small>{label(f.id)}</button></li>)}</ul>
      </>}
      {selected && <>
        {leaves && <><h4>이 항목과 연결된 계산 근거</h4>
          {refs.has(selected) ? <ul>{refs.get(selected)!.map(id => <li key={id}><button type="button"
            onClick={() => inspect?.(id)}>{title?.(id)}</button></li>)}</ul> :
            <p>이 항목을 참조하는 근거가 이번 목표의 계산 결과에 없습니다.</p>}</>}
        <button type="button" className="ctl proof-all-flows" onClick={() => select(null)}>흐름 목록으로</button>
      </>}
    </aside>
  </div>;
}
