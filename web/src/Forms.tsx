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
        <button className="icon-button" aria-label="Close" onClick={close}>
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
        {empty && <option value="">None</option>}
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
        Display name
        <input
          autoFocus
          value={label}
          onChange={(e) => setLabel(e.target.value)}
          required
        />
      </label>
      <label>
        Element ID
        <input
          value={id}
          pattern="[a-z][A-Za-z0-9_]*"
          title="Lowercase initial letter, letters, digits, and underscores"
          onChange={(e) => setId(e.target.value)}
          required
        />
      </label>
      <p className="hint">
        The ID is the unique name used in generated inputs and stays fixed after creation.
      </p>
      {!["satellite", "attacker", "ground_station"].includes(kind) && (
        <AssetSelect
          label="Area to add to (optional)"
          nodes={nodes.filter((n) => n.container)}
          value={parent}
          change={setParent}
          empty
        />
      )}
      <div className="modal-actions">
        <button type="button" onClick={close}>
          Cancel
        </button>
        <button className="primary">Add element</button>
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
        label="Source element"
      />
      <AssetSelect
        nodes={nodes}
        value={target}
        change={setTarget}
        label="Destination element"
      />
      <label>
        Connection type
        <select required value={kind} onChange={(e) => setKind(e.target.value)}>
          <option value="" disabled>
            Select a connection type for analysis
          </option>
          {Object.entries(FLOW_KINDS).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
      </label>
      <label>
        Carried data / flow name
        <input
          value={label}
          onChange={(e) => setLabel(e.target.value)}
          placeholder="For example: control command, telemetry, boot image"
        />
      </label>
      {design ? (
        <>
          <div className="notice">
            {kind === "data_flow"
              ? "A data flow can be added without a protocol or port. It remains in the DFD and alone implies neither access nor a vulnerability. Select a connection type when communication details are known."
              : "RF and ISL links are calculated from the scenario. A calculated link for the same endpoint pair and direction is displayed with this annotation as one line."}
          </div>
          <label className="inline-check">
            <input
              type="checkbox"
              checked={excluded}
              onChange={(e) => setExcluded(e.target.checked)}
            />
            Mark this flow as an annotation excluded from analysis
          </label>
        </>
      ) : (
        <>
          {kind && (
            <p className="hint">
              This connection is extracted as a static.P{" "}
              {kind === "internal_bus" ? "internalBusConnection" : "hacl"}{" "}
              fact.
            </p>
          )}
          {kind && (
            <label>
              Protocol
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
              Port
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
          Cancel
        </button>
        <button className="primary" disabled={!source || !target || !kind}>
          {flow ? "Edit connection" : "Add connection"}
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
      statement.fact.arguments.map((_, i) => `Argument ${i + 1}`),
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
        Properties Type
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
        Values are saved as Prolog arguments. Use an English atom for names; enclose spaces, paths, and CVE names
        in single quotes, for example 'CVE-2026-1234'.
      </p>
      <div className="modal-actions">
        <button type="button" onClick={close}>
          Cancel
        </button>
        <button className="primary">Apply properties</button>
      </div>
    </form>
  );
}
