import { useEffect, useState } from "react";
import {
  Crosshair,
  Flag,
  Plus,
  Trash2,
  Pencil,
  ArrowRight,
  SlidersHorizontal,
  Shield,
  X,
} from "lucide-react";
import { AssetIcon } from "./Canvas";
import { AssetSelect } from "./Forms";
import { SettingsForm } from "./Fields";
import { isFlowSelected } from "./physicalFlows";
import MissionRelations from "./MissionRelations";
import PublicSources from "./PublicSources";
import { HostAccounts, StorageProperties } from "./StorageProperties";
import GoalEditor from "./GoalEditor";
import {
  FLOW_KINDS,
  KINDS,
  type View,
  type Asset,
  type Boundary,
  type Catalog,
  type Command,
  type Dict,
} from "./types";

const structural = new Set([
  "attacker",
  "satellite",
  "groundStation",
  "componentOf",
  "attackerLocated",
  "attackGoal",
  "internalBusConnection",
  "hacl",
  "compLink",
]);
export default function Inspector({
  view,
  selected,
  catalog,
  command,
  modal,
  busy,
  close,
}: {
  view: View;
  selected: string | null;
  catalog: Catalog;
  command: Command;
  modal: (m: Dict) => void;
  busy: boolean;
  close: () => void;
}) {
  const asset = view.graph.nodes.find((n) => n.id === selected);
  const flow = view.graph.flows.find((f) => isFlowSelected(f, selected));
  const boundary = view.graph.boundaries.find((b) => b.id === selected);
  return (
    <aside className="inspector">
      <div className="panel-title">
        <SlidersHorizontal size={16} />
        Properties
        <button
          className="icon-button inspector-close"
          aria-label="Close Properties panel"
          onClick={close}
        >
          <X size={16} />
        </button>
      </div>
      {asset ? (
        <AssetProperties
          key={asset.id}
          {...{ asset, view, catalog, command, modal, busy }}
        />
      ) : flow ? (
        <div className="inspector-content">
          <span className="eyebrow">CONNECTION</span>
          <h2>
            {flow.origin === "computed"
              ? "Calculated physical RF/ISL result"
              : FLOW_KINDS[flow.kind]}
          </h2>
          {flow.label && <h3>{flow.label}</h3>}
          {!!flow.crosses_boundaries?.length && (
            <div className="notice">
              Trust boundary {flow.crosses_boundaries.length}passing
              trust boundaries.
            </div>
          )}
          <div className="flow-direction">
            <code>{flow.source}</code>
            <ArrowRight size={16} />
            <code>{flow.target}</code>
          </div>
          {flow.origin === "computed" ? (
            <>
              {!!flow.design_flows?.length && (
                <div className="merged-flow-design">
                  <p className="hint">
                    The design flow and calculated result appear as one line. The entered
                    The name and path are preserved.
                  </p>
                  {flow.design_flows.map((design) => (
                    <div key={design.id}>
                      <p>
                        <b>Entered flow:</b>{" "}
                        {design.label || FLOW_KINDS[design.kind]}
                      </p>
                      {design.analysis_excluded !== true && (
                        <p className="notice warning">
                          The entered flow remains in the DFD. RF/ISL connectivity is calculated
                          from terminal properties and the scenario. Drawing a line alone does not imply
                          physical contact or attack permission.
                        </p>
                      )}
                      <button
                        disabled={busy}
                        onClick={() => modal({ type: "flow", flow: design })}
                      >
                        {design.analysis_excluded ? "Edit annotation" : "Edit flow"}
                      </button>
                      <button
                        className="subtle"
                        disabled={busy}
                        onClick={() =>
                          void command({ type: "delete_flow", id: design.id })
                        }
                      >
                        {design.analysis_excluded ? "Delete annotation" : "Delete flow"}
                      </button>
                    </div>
                  ))}
                </div>
              )}
              <div className="notice">
                {flow.component_level
                  ? "A component link combining declared terminals and host connectivity."
                  : "Communication opportunity between an external attacker and a terminal. An attacker with a separate terminal is linked to that transceiver element."}
              </div>
              <p className="hint">
                Drag the line or label to adjust its curve. Endpoints and
                direction follow the calculation; moving the path does not change
                analysis inputs.
              </p>
              <button
                disabled={busy || !flow.route_offset}
                onClick={() =>
                  void command({
                    type: "flow_route",
                    id: flow.id,
                    offset: null,
                  })
                }
              >
                Auto-layout path
              </button>
              <p>
                Quality: {flow.quality === "frame" ? "Frame compatible" : "Physical link"} ·{" "}
                {flow.evidence?.total_passes}contact windows
              </p>
              <p className="hint">
                {flow.source_host} → {flow.target_host} · {flow.direction}
              </p>
              <details open className="physical-evidence">
                <summary>Calculated evidence · UTC</summary>
                {flow.evidence?.facts.map((fact) => (
                  <code key={fact}>{fact}</code>
                ))}
                {flow.derived_fact && <code>{flow.derived_fact}</code>}
                {flow.evidence?.windows.map((window, i) => (
                  <p key={i}>
                    {window.start}
                    <br />→ {window.end}
                  </p>
                ))}
              </details>
              <p className="hint">
                This line is calculated. Changes to terminal RF/ISL properties, host physical
                settings, or analysis time recalculate it. The calculated result is not
                fixed in static.P.
              </p>
            </>
          ) : (
            <>
              <p className="hint">
                {flow.origin === "design"
                  ? "A design line stored in the project; it does not establish physical connectivity."
                  : "A connection exported as an input fact for the original analysis engine."}
              </p>
              {flow.arguments.length > 0 && (
                <p>Protocol / port: {flow.arguments.join(" · ")}</p>
              )}
              <button onClick={() => modal({ type: "flow", flow })}>
                <Pencil size={14} />
                Edit connection
              </button>
              <p className="hint">
                Drag the line or label to change its path. Hover over an endpoint and drag it to another
                another element's handle to reconnect it.
              </p>
              <button
                disabled={busy || !flow.route_offset}
                onClick={() =>
                  void command({
                    type: "flow_route",
                    id: flow.id,
                    offset: null,
                  })
                }
              >
                Auto-layout path
              </button>
              <button
                className="danger subtle"
                onClick={() =>
                  void command({ type: "delete_flow", id: flow.id })
                }
              >
                <Trash2 size={14} />
                Delete connection
              </button>
              <p className="hint">
                {flow.origin === "declared"
                  ? view.project.statements.find((s) => s.id === flow.id)
                      ?.fact && "This connection is included in static.P."
                  : flow.analysis_excluded
                    ? "An analysis-excluded annotation stored in DFD comments."
                    : ["rf", "isl"].includes(flow.kind)
                      ? "Communication is calculated from terminal properties and the scenario. A design line alone does not guarantee contact."
                      : "This is a generic data flow. Analysis and export remain available; communication details are optional."}
              </p>
            </>
          )}
        </div>
      ) : boundary ? (
        <BoundaryProperties
          key={JSON.stringify(boundary)}
          boundary={boundary}
          nodes={view.graph.nodes}
          command={command}
        />
      ) : (
        <div className="inspector-empty">
          <SlidersHorizontal size={27} />
          <h3>Select an element</h3>
          <p>
            View an element's properties and physical settings, and
            <br />
            edit its attack Entry and target status.
          </p>
          <div className="mini-guide">
            <span>
              <b className="entry">ENTRY</b>Attack entry location
            </span>
            <span>
              <b className="target">TARGET</b>Asset to protect
            </span>
          </div>
        </div>
      )}
    </aside>
  );
}
const modeLabels: Record<string, string> = {
  "": "Not specified",
  nominal: "Nominal",
  safe: "Safe",
  test: "Test",
};

function OperatingMode({
  asset,
  nodes,
  command,
  busy,
}: {
  asset: Asset;
  nodes: Asset[];
  command: Command;
  busy: boolean;
}) {
  const mode = asset.operating_mode ?? "";
  const byId = new Map(nodes.map((node) => [node.id, node]));
  const visited = new Set([asset.id]);
  let parent = byId.get(asset.parent_id ?? "");
  while (parent && parent.kind !== "satellite" && !visited.has(parent.id)) {
    visited.add(parent.id);
    parent = byId.get(parent.parent_id ?? "");
  }
  const satelliteMode = parent?.operating_mode ?? "";
  return (
    <section className="property-section">
      <label>
        {asset.kind === "satellite"
          ? "Satellite operating mode"
          : "Operating mode of this component"}
        <select
          value={mode}
          disabled={busy}
          onChange={(e) =>
            void command({
              type: "operating_mode",
              id: asset.id,
              mode: e.target.value,
            })
          }
        >
          {Object.entries(modeLabels).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
          {mode && !Object.hasOwn(modeLabels, mode) && (
            <option value={mode}>{mode}</option>
          )}
        </select>
      </label>
      {parent?.kind === "satellite" && (
        <p className="hint">
          Parent satellite mode: {modeLabels[satelliteMode] ?? satelliteMode} (
          {parent.label})
        </p>
      )}
    </section>
  );
}

function AssetProperties({
  asset,
  view,
  catalog,
  command,
  modal,
  busy,
}: {
  asset: Asset;
  view: View;
  catalog: Catalog;
  command: Command;
  modal: (m: Dict) => void;
  busy: boolean;
}) {
  const [label, setLabel] = useState(asset.label);
  const [parent, setParent] = useState(asset.parent_id || "");
  const [dfd, setDfd] = useState(asset.dfd_type);
  const [tab, setTab] = useState("basic");
  useEffect(() => {
    setLabel(asset.label);
    setParent(asset.parent_id || "");
    setDfd(asset.dfd_type);
  }, [asset.label, asset.parent_id, asset.dfd_type]);
  const facts = view.project.statements.filter(
    (s) =>
      s.fact &&
      s.fact.arguments.includes(asset.id) &&
      !(
        asset.operating_mode !== undefined &&
        s.fact.predicate === "operatingMode"
      ) &&
      !structural.has(s.fact.predicate),
  );
  const physical = ["satellite", "ground_station", "attacker"].includes(
    asset.kind,
  );
  return (
    <>
      <div className="asset-heading">
        <span className={`big-icon kind-${asset.kind}`}>
          <AssetIcon kind={asset.kind} size={23} />
        </span>
        <div>
          <h2>{asset.label}</h2>
          <code>{asset.id}</code>
        </div>
      </div>
      <div className="property-tabs">
        <button
          className={tab === "basic" ? "active" : ""}
          onClick={() => setTab("basic")}
        >
          Basic
        </button>
        <button
          className={tab === "security" ? "active" : ""}
          onClick={() => setTab("security")}
        >
          Security properties
        </button>
        {physical && (
          <button
            className={tab === "physical" ? "active" : ""}
            onClick={() => setTab("physical")}
          >
            Physical settings
          </button>
        )}
      </div>
      <div className="inspector-content">
        {tab === "basic" && (
          <>
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                await command({
                  type: "update_node",
                  id: asset.id,
                  label,
                  dfd_type: dfd,
                  spatial: true,
                });
              }}
            >
              <label>
                Display name
                <input
                  value={label}
                  onChange={(e) => setLabel(e.target.value)}
                  required
                />
              </label>
              {!asset.container && (
                <label>
                  DFD shape
                  <select value={dfd} onChange={(e) => setDfd(e.target.value)}>
                    {["process", "data_store", "external_entity"].map((k) => (
                      <option key={k} value={k}>
                        {KINDS[k]}
                      </option>
                    ))}
                  </select>
                </label>
              )}
              {!asset.container && (
                <p className="hint">
                  Containing area:{" "}
                  {view.graph.nodes.find((n) => n.id === asset.parent_id)
                    ?.label || "Outside an area"}
                  <br />
                  Drag the element into or out of an area to change this.
                </p>
              )}
              {asset.container && (
                <label className="inline-check">
                  <input
                    type="checkbox"
                    checked={asset.trust_boundary ?? true}
                    onChange={(e) =>
                      void command({
                        type: "update_node",
                        id: asset.id,
                        trust_boundary: e.target.checked,
                      })
                    }
                  />
                  Mark this asset area as a trust boundary
                </label>
              )}
              {asset.description && <p className="hint">{asset.description}</p>}
              <button className="full" disabled={busy}>
                Apply default properties
              </button>
            </form>
            {asset.operating_mode !== undefined && (
              <OperatingMode
                nodes={view.graph.nodes}
                {...{ asset, command, busy }}
              />
            )}
            {asset.onboard_functions !== undefined && (
              <section className="property-section">
                <h3>Onboard functions</h3>
                <div className="capabilities">
                  {Object.entries(catalog.onboard_functions).map(
                    ([name, label]) => (
                      <label key={name}>
                        <input
                          type="checkbox"
                          disabled={busy}
                          checked={
                            asset.onboard_functions?.includes(name) ?? false
                          }
                          onChange={(e) =>
                            void command({
                              type: "onboard_function",
                              id: asset.id,
                              function: name,
                              enabled: e.target.checked,
                            })
                          }
                        />
                        {label}
                      </label>
                    ),
                  )}
                </div>
              </section>
            )}
            {asset.storage && (
              <StorageProperties
                key={asset.id}
                nodes={view.graph.nodes}
                {...{ asset, catalog, command, busy }}
              />
            )}
            {["ground_station", "satellite"].includes(asset.kind) && (
              <MissionRelations
                key={asset.id}
                {...{ asset, view, command, busy }}
              />
            )}
            <section className="property-section">
              <h3>Attack entry and goals</h3>
              <div className="role-buttons">
                <button
                  className={asset.entry ? "role-entry active" : ""}
                  disabled={busy || asset.entry}
                  onClick={() => void command({ type: "entry", id: asset.id })}
                >
                  <Flag size={14} />
                  {asset.entry ? "Entry selected" : "Set Entry"}
                </button>
                <button
                  className={asset.target ? "role-target active" : ""}
                  disabled={busy || asset.target}
                  onClick={() => {
                    if (
                      !view.project.statements.some(
                        (s) => s.fact?.predicate === "attackGoal",
                      ) ||
                      confirm(
                        "Changing the target clears the current attack goals. Continue?",
                      )
                    )
                      void command({ type: "target", id: asset.id });
                  }}
                >
                  <Crosshair size={14} />
                  {asset.target ? "Target selected" : "Set target"}
                </button>
              </div>
              <p className="hint">
                Entry is the attack starting point. Set the attacker's initial capabilities under Security
                properties.
              </p>
              {asset.target && (
                <GoalEditor {...{ asset, view, catalog, command, busy }} />
              )}
            </section>
            <section className="property-section">
              <h3>Manage element</h3>
              <button
                className="danger full"
                onClick={() => {
                  if (
                    confirm(
                      `Delete '${asset.label}' and its child components, related flows, and properties? This can be undone.`,
                    )
                  )
                    void command({ type: "delete_node", id: asset.id });
                }}
              >
                <Trash2 size={14} />
                Delete element
              </button>
            </section>
          </>
        )}
        {tab === "security" && (
          <>
            {asset.kind === "satellite" && (
              <PublicSources
                asset={asset}
                groups={catalog.public_source_groups}
                {...{ command, busy }}
              />
            )}
            {asset.host_accounts !== undefined && (
              <HostAccounts {...{ asset, command, busy }} />
            )}
            <h3>Functions and initial capabilities</h3>
            <div className="capabilities">
              {Object.entries(catalog.capabilities).map(
                ([predicate, label]) => (
                  <label key={predicate}>
                    <input
                      type="checkbox"
                      disabled={busy}
                      checked={facts.some(
                        (s) =>
                          s.fact?.predicate === predicate &&
                          s.fact.arguments.length === 1,
                      )}
                      onChange={(e) =>
                        void command({
                          type: "capability",
                          id: asset.id,
                          predicate,
                          enabled: e.target.checked,
                        })
                      }
                    />
                    {label}
                  </label>
                ),
              )}
            </div>
            <section className="property-section">
              <div className="section-title">
                <h3>Services, vulnerabilities, and protocols</h3>
                <button
                  className="icon-button"
                  title="Add security property"
                  aria-label="Add security property"
                  onClick={() => modal({ type: "fact", asset })}
                >
                  <Plus size={17} />
                </button>
              </div>
              <p className="hint">
                Initial conditions such as credentials and physical access can also be added as properties.
              </p>
              {facts
                .filter(
                  (s) =>
                    !Object.hasOwn(asset.public_sources ?? {}, s.id) &&
                    !Object.hasOwn(asset.host_accounts ?? {}, s.id) &&
                    !(
                      s.fact!.predicate in catalog.capabilities &&
                      s.fact!.arguments.length === 1
                    ),
                )
                .map((s) => (
                  <div className="fact-row" key={s.id}>
                    <div>
                      <strong>
                        {catalog.fact_forms[s.fact!.predicate]?.[0] ||
                          s.fact!.predicate}
                      </strong>
                      <code>{s.fact!.arguments.join(", ")}</code>
                    </div>
                    <button
                      className="icon-button"
                      aria-label={`${s.fact!.predicate} Edit`}
                      onClick={() =>
                        modal({ type: "fact", asset, statement: s })
                      }
                    >
                      <Pencil size={13} />
                    </button>
                    <button
                      className="icon-button danger"
                      aria-label={`${s.fact!.predicate} Delete`}
                      onClick={() =>
                        void command({ type: "delete_fact", id: s.id })
                      }
                    >
                      <XSmall />
                    </button>
                  </div>
                ))}
              <button
                className="full subtle"
                onClick={() => modal({ type: "fact", asset })}
              >
                <Plus size={14} />
                Properties Add
              </button>
            </section>
          </>
        )}
        {tab === "physical" && (
          <SettingsForm
            key={JSON.stringify(asset.physical)}
            initial={asset.physical || { id: asset.id }}
            kind={asset.kind}
            targets={view.graph.nodes
              .filter(
                (n) =>
                  n.id !== asset.id &&
                  n.physical &&
                  ["satellite", "ground_station", "attacker"].includes(n.kind),
              )
              .map((n) => ({ id: n.id, label: n.label }))}
            busy={busy}
            onSave={(config) =>
              command({ type: "physical", id: asset.id, config })
            }
          />
        )}
      </div>
    </>
  );
}
function XSmall() {
  return <Trash2 size={13} />;
}
function BoundaryProperties({
  boundary,
  nodes,
  command,
}: {
  boundary: Boundary;
  nodes: Asset[];
  command: Command;
}) {
  const [value, setValue] = useState(boundary);
  return (
    <div className="inspector-content">
      <span className="eyebrow">TRUST BOUNDARY</span>
      <h2>
        <Shield size={18} />
        Trust boundary
      </h2>
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          await command({
            type: "container_resize",
            id: value.id,
            label: value.label,
            width: value.width,
            height: value.height,
          });
        }}
      >
        <label>
          Boundary name
          <input
            value={value.label}
            onChange={(e) => setValue({ ...value, label: e.target.value })}
          />
        </label>
        <div className="field-grid">
          {(["width", "height"] as const).map((key) => (
            <label key={key}>
              {key === "width" ? "Width" : "Height"}
              <input
                type="number"
                min={key === "width" ? 220 : 180}
                value={value[key]}
                onChange={(e) =>
                  setValue({ ...value, [key]: Number(e.target.value) })
                }
              />
            </label>
          ))}
        </div>
        <p className="hint">
          Dragging the boundary title, border, or empty interior moves its elements. Before shrinking
          it, place the elements within the new boundary.
        </p>
        <h3>Elements inside the area · {boundary.members.length}</h3>
        <div className="contained-list">
          {boundary.members.map((id) => (
            <span key={id}>{nodes.find((n) => n.id === id)?.label || id}</span>
          ))}
          {!boundary.members.length && (
            <p className="hint">
              Move the entire element into the area to include it automatically.
            </p>
          )}
        </div>
        <button className="full">Apply boundary</button>
      </form>
      <button
        className="danger full subtle"
        onClick={() =>
          void command({ type: "delete_boundary", id: boundary.id })
        }
      >
        <Trash2 size={14} />
        Delete boundary · keep elements
      </button>
    </div>
  );
}
