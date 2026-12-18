import { useEffect, useMemo, useRef, useState } from "react";
import type { ReactFlowInstance } from "@xyflow/react";
import { X, Focus, Maximize, Route } from "lucide-react";
import Canvas from "./Canvas";
import { displayFlows } from "./physicalFlows";
import type { Dict, Flow, View } from "./types";

const TITLES: Record<string, string> = {
  canUseRFTransmitter: "공격자 송신 장비 확보",
  canUseRFReceiver: "공격자 수신 장비 확보",
  reconRFLinkInfo: "RF 링크 정보 확보",
  reconCommandingInfo: "명령 정보 확보",
  activeScanRF: "능동 RF 스캔",
  rogueGroundAccess: "비인가 지상국 접근",
  spoofRF: "RF 명령 위조",
  netAccess: "서비스 접근",
  execCode: "코드 실행",
  spoofInternal: "내부 버스 메시지 위장",
  operationAccess: "작업 권한 확보",
  modifyOnBoardValues: "탑재 값 변경",
  replayCmd: "명령 재전송",
  lateralMovementComp: "구성요소 간 이동",
  crosslinkHopComp: "위성 간 링크 이동",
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
          <h2 id="dfd-path-title">경로 {rank} · DFD에서 보기</h2>
          <p>
            {dfd.project_name} · {new Date(createdAt).toLocaleString()} 실행
            당시 모델
          </p>
        </div>
        <button onClick={onClose} aria-label="DFD 경로 창 닫기">
          <X size={20} />
        </button>
      </header>
      <div className="dfd-path-toolbar">
        <div className="dfd-path-legend">
          <span>
            <i className="used" />
            경로에 사용된 요소·연결
          </span>
          <span>
            <i className="focused" />
            선택한 단계·항목
          </span>
          <span>
            <i />그 밖의 DFD
          </span>
        </div>
        <div>
          <button onClick={() => fit(true)}>
            <Focus size={15} />
            경로에 맞춤
          </button>
          <button onClick={() => fit(false)}>
            <Maximize size={15} />
            전체 DFD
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
        <aside className="dfd-path-sidebar" aria-label="DFD 경로 단계와 근거">
          <h3>
            <Route size={17} /> 경로 단계
          </h3>
          <p className="hint">
            번호는 증명 의존관계를 따라 읽는 순서입니다. 실제 공격 시간 순서나
            성공을 보장하지 않습니다.
          </p>
          <button
            className="dfd-path-reset"
            onClick={() => {
              setStepId(null);
              setSelected(null);
            }}
          >
            경로 전체 강조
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
                  <small>{s.techniques.join(" · ") || "성립 조건"}</small>
                </span>
              </button>
            ))}
          </div>
          {step && (
            <section
              ref={evidencePanel}
              className="dfd-path-evidence"
              aria-label="선택한 단계 근거"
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
                  선행 조건 단계:{" "}
                  {step.depends_on
                    .map(
                      (id: number) => steps.findIndex((s) => s.id === id) + 1,
                    )
                    .join(", ")}
                </p>
              )}
              <h4>필요한 조건</h4>
              <ul>
                {step.prerequisites.map((n: Dict) => (
                  <li key={n.id}>
                    <code>{n.label}</code>
                    <small>
                      {n.type === "LEAF" ? "입력 사실" : "규칙으로 도출"}
                    </small>
                  </li>
                ))}
              </ul>
              <details>
                <summary>적용 규칙</summary>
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
              aria-label="선택한 DFD 요소 근거"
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
                  <h4>관련 단계</h4>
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
                  이 요소에 연결되는 기법 단계가 없습니다. DFD에 존재하는 모든
                  연결이 선택한 공격 경로에 사용되지는 않습니다.
                </p>
              )}
            </section>
          )}
          {!step && !selected && (
            <p className="hint">
              단계를 누르면 해당 위치가 주황색으로 표시됩니다. DFD의 요소나
              연결을 눌러 관련 근거를 확인할 수도 있습니다.
            </p>
          )}
          {!!dfd.unmapped_connections.length && (
            <details className="dfd-path-evidence">
              <summary>
                DFD 연결로 특정하지 못한 근거 {dfd.unmapped_connections.length}
                개
              </summary>
              <p className="hint">
                단말 또는 연결을 특정할 수 없어 선을 추가하지 않았습니다.
              </p>
              {dfd.unmapped_connections.map((s: string) => (
                <code key={s}>{s}</code>
              ))}
            </details>
          )}
        </aside>
      </div>
      <footer className="dfd-path-footer">
        분석에 사용된 가정에서 도출한 경로입니다. 선은 데이터 흐름 방향이며,
        실제 공격 성공을 확인한 결과는 아닙니다.
      </footer>
    </dialog>
  );
}
