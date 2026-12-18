import { useEffect, useRef, useState, type ReactNode } from "react";
import { X } from "lucide-react";
import {
  KINDS,
  FLOW_KINDS,
  type Dict,
  type Asset,
  type Flow,
  type Catalog,
  type Statement,
  type Command,
} from "./types";

export function Modal({
  title,
  close,
  children,
}: {
  title: string;
  close: () => void;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const el = ref.current!;
    el.showModal();
    return () => el.close();
  }, []);
  return (
    <dialog
      ref={ref}
      onCancel={close}
      onClick={(e) => {
        if (e.target === e.currentTarget) close();
      }}
    >
      <div className="modal-head">
        <h2>{title}</h2>
        <button className="icon-button" aria-label="닫기" onClick={close}>
          <X size={19} />
        </button>
      </div>
      {children}
    </dialog>
  );
}
export function AssetSelect({
  nodes,
  value,
  change,
  label,
  empty = false,
}: {
  nodes: Asset[];
  value: string;
  change: (v: string) => void;
  label: string;
  empty?: boolean;
}) {
  return (
    <label>
      {label}
      <select
        value={value}
        onChange={(e) => change(e.target.value)}
        required={!empty}
      >
        {empty && <option value="">없음</option>}
        {nodes.map((n) => (
          <option key={n.id} value={n.id}>
            {n.label} · {n.id}
          </option>
        ))}
      </select>
    </label>
  );
}

export function AddNodeForm({
  kind,
  title,
  initialParent,
  nodes,
  position,
  command,
  close,
}: {
  kind: string;
  title: string;
  initialParent?: string;
  nodes: Asset[];
  position: { x: number; y: number };
  command: Command;
  close: () => void;
}) {
  let count = 1;
  while (nodes.some((n) => n.id === `${kind}_${count}`)) count++;
  const [id, setId] = useState(`${kind}_${count}`);
  const [label, setLabel] = useState(title);
  const [parent, setParent] = useState(initialParent || "");
  return (
    <form
      onSubmit={async (e) => {
        e.preventDefault();
        if (
          await command({
            type: "add_node",
            spatial: true,
            kind,
            id,
            label,
            parent_id: parent,
            ...position,
          })
        )
          close();
      }}
    >
      <label>
        표시 이름
        <input
          autoFocus
          value={label}
          onChange={(e) => setLabel(e.target.value)}
          required
        />
      </label>
      <label>
        요소 ID
        <input
          value={id}
          pattern="[a-z][A-Za-z0-9_]*"
          title="소문자로 시작하는 영문·숫자·밑줄"
          onChange={(e) => setId(e.target.value)}
          required
        />
      </label>
      <p className="hint">
        ID는 입력 코드에서 사용하는 고유 이름입니다. 생성 후에는 유지됩니다.
      </p>
      {!["satellite", "attacker", "ground_station"].includes(kind) && (
        <AssetSelect
          label="추가할 영역 (선택)"
          nodes={nodes.filter((n) => n.container)}
          value={parent}
          change={setParent}
          empty
        />
      )}
      <div className="modal-actions">
        <button type="button" onClick={close}>
          취소
        </button>
        <button className="primary">요소 추가</button>
      </div>
    </form>
  );
}

export function FlowForm({
  nodes,
  flow,
  initial,
  command,
  close,
}: {
  nodes: Asset[];
  flow?: Flow;
  initial?: Dict;
  command: Command;
  close: () => void;
}) {
  const [source, setSource] = useState(
    flow?.source ||
      initial?.source ||
      nodes.find((n) => !n.container)?.id ||
      "",
  );
  const [target, setTarget] = useState(
    flow?.target ||
      initial?.target ||
      nodes.filter((n) => !n.container)[1]?.id ||
      nodes.find((n) => !n.container)?.id ||
      "",
  );
  const [kind, setKind] = useState(flow?.kind || "data_flow");
  const [label, setLabel] = useState(flow?.label || "");
  const [protocol, setProtocol] = useState(flow?.arguments[0] || "");
  const [port, setPort] = useState(flow?.arguments[1] || "");
  const [excluded, setExcluded] = useState(flow?.analysis_excluded || false);
  const design = ["data_flow", "rf", "isl"].includes(kind);
  nodes = nodes.filter(
    (n) => !n.container || n.id === flow?.source || n.id === flow?.target,
  );
  return (
    <form
      onSubmit={async (e) => {
        e.preventDefault();
        if (
          await command({
            type: flow ? "update_flow" : "add_flow",
            id: flow?.id,
            source,
            target,
            kind,
            label,
            analysis_excluded: excluded,
            protocol,
            port: Number(port),
            source_handle: initial?.sourceHandle || flow?.source_handle,
            target_handle: initial?.targetHandle || flow?.target_handle,
          })
        )
          close();
      }}
    >
      <AssetSelect
        nodes={nodes}
        value={source}
        change={setSource}
        label="출발 요소"
      />
      <AssetSelect
        nodes={nodes}
        value={target}
        change={setTarget}
        label="도착 요소"
      />
      <label>
        연결 종류
        <select required value={kind} onChange={(e) => setKind(e.target.value)}>
          <option value="" disabled>
            분석에 사용할 연결 종류를 선택하세요
          </option>
          {Object.entries(FLOW_KINDS).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
      </label>
      <label>
        전달 데이터 / 흐름 이름
        <input
          value={label}
          onChange={(e) => setLabel(e.target.value)}
          placeholder="예: 제어 명령, 텔레메트리, 부트 이미지"
        />
      </label>
      {design ? (
        <>
          <div className="notice">
            {kind === "data_flow"
              ? "프로토콜·포트 없이 데이터 흐름을 추가할 수 있습니다. DFD에 보존되며, 이 선만으로 통신 접근 권한이나 취약점을 가정하지 않습니다. 구체적인 통신 조건을 분석하려면 연결 종류를 선택할 수 있습니다."
              : "RF·ISL은 시나리오로 계산합니다. 같은 방향의 같은 단말 쌍에 계산 결과가 생기면 이 주석과 하나의 선으로 표시됩니다."}
          </div>
          <label className="inline-check">
            <input
              type="checkbox"
              checked={excluded}
              onChange={(e) => setExcluded(e.target.checked)}
            />
            이 흐름을 분석에서 제외하는 주석으로 지정
          </label>
        </>
      ) : (
        <>
          {kind && (
            <p className="hint">
              이 연결은 static.P의{" "}
              {kind === "internal_bus" ? "internalBusConnection" : "hacl"}{" "}
              사실로 추출됩니다.
            </p>
          )}
          {kind && (
            <label>
              프로토콜
              <input
                required
                pattern="[a-z][A-Za-z0-9_]*"
                value={protocol}
                onChange={(e) => setProtocol(e.target.value)}
              />
            </label>
          )}
          {kind === "network_access" && (
            <label>
              포트
              <input
                type="number"
                min={0}
                max={65535}
                step={1}
                value={port}
                onChange={(e) => setPort(e.target.value)}
                required
              />
            </label>
          )}
        </>
      )}
      <div className="modal-actions">
        <button type="button" onClick={close}>
          취소
        </button>
        <button className="primary" disabled={!source || !target || !kind}>
          {flow ? "연결 수정" : "연결 추가"}
        </button>
      </div>
    </form>
  );
}

export function FactForm({
  asset,
  catalog,
  statement,
  command,
  close,
}: {
  asset: Asset;
  catalog: Catalog;
  statement?: Statement;
  command: Command;
  close: () => void;
}) {
  const options = { ...catalog.fact_forms };
  if (statement?.fact && !options[statement.fact.predicate])
    options[statement.fact.predicate] = [
      statement.fact.predicate,
      statement.fact.arguments.map((_, i) => `인자 ${i + 1}`),
    ];
  const [predicate, setPredicate] = useState(
    statement?.fact?.predicate || "networkServiceInfo",
  );
  const [args, setArgs] = useState(
    statement?.fact?.arguments || [asset.id, "service", "tcp", "443", "user"],
  );
  return (
    <form
      onSubmit={async (e) => {
        e.preventDefault();
        if (
          await command({
            type: "fact",
            predicate,
            arguments: args,
            statement_id: statement?.id,
          })
        )
          close();
      }}
    >
      <label>
        속성 종류
        <select
          value={predicate}
          disabled={!!statement}
          onChange={(e) => {
            setPredicate(e.target.value);
            setArgs(
              options[e.target.value][1].map((_, i) =>
                i === 0 ? asset.id : "",
              ),
            );
          }}
        >
          {Object.entries(options).map(([k, [label]]) => (
            <option key={k} value={k}>
              {label} · {k}
            </option>
          ))}
        </select>
      </label>
      {options[predicate][1].map((label, i) => (
        <label key={i}>
          {label}
          <input
            required
            value={args[i] || ""}
            onChange={(e) =>
              setArgs((old) =>
                old.map((v, j) => (j === i ? e.target.value : v)),
              )
            }
          />
        </label>
      ))}
      <p className="hint">
        값은 Prolog 인자로 저장됩니다. 이름은 영문 atom을, 공백·경로·CVE 이름은
        작은따옴표로 감싸 입력하세요. 예: 'CVE-2026-1234'.
      </p>
      <div className="modal-actions">
        <button type="button" onClick={close}>
          취소
        </button>
        <button className="primary">속성 적용</button>
      </div>
    </form>
  );
}
