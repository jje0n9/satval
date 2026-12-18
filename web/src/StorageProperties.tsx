import { useState } from "react";
import { Plus, X } from "lucide-react";
import type { Asset, Catalog, Command } from "./types";

function IdList({
  title,
  description,
  label,
  placeholder,
  values,
  busy,
  change,
}: {
  title: string;
  description: string;
  label: string;
  placeholder: string;
  values: string[];
  busy: boolean;
  change: (id: string, enabled: boolean) => Promise<boolean>;
}) {
  const [draft, setDraft] = useState("");
  const id = draft.trim();
  return (
    <section className="property-section inventory-section" aria-label={title}>
      <h3>{title}</h3>
      <p className="hint">{description}</p>
      <ul className="inventory-list">
        {values.map((value) => (
          <li key={value}>
            <code>{value}</code>
            <button
              className="icon-button"
              aria-label={value + " Delete"}
              disabled={busy}
              onClick={() => void change(value, false)}
            >
              <X size={14} />
            </button>
          </li>
        ))}
      </ul>
      <form
        onSubmit={async (event) => {
          event.preventDefault();
          if (await change(id, true)) setDraft("");
        }}
      >
        <label>
          {label}
          <input
            value={draft}
            placeholder={placeholder}
            required
            pattern="[a-z][A-Za-z0-9_]*"
            title="Lowercase initial letter, letters, digits, and underscores"
            disabled={busy}
            onChange={(event) => setDraft(event.target.value)}
          />
        </label>
        <button disabled={busy || !id || values.includes(id)}>
          <Plus size={14} />
          Add
        </button>
      </form>
    </section>
  );
}

export function HostAccounts({
  asset,
  command,
  busy,
}: {
  asset: Asset;
  command: Command;
  busy: boolean;
}) {
  return (
    <IdList
      title="Local login account"
      label="Account ID"
      placeholder="For example: acct_operator"
      description="Enter the model ID of an account on this host. No password is required."
      values={[...new Set(Object.values(asset.host_accounts ?? {}))]}
      busy={busy}
      change={(account, enabled) =>
        command({ type: "host_account", id: asset.id, account, enabled })
      }
    />
  );
}

export function StorageProperties({
  asset,
  nodes,
  catalog,
  command,
  busy,
}: {
  asset: Asset;
  nodes: Asset[];
  catalog: Catalog;
  command: Command;
  busy: boolean;
}) {
  const store = asset.storage!;
  const [chosen, setChosen] = useState(
    () => Object.keys(store.materials)[0] ?? "",
  );
  const hosts = nodes.filter(
    (n) => n.host_accounts !== undefined && n.id !== asset.id,
  );
  const satellites = new Map(
    nodes.filter((n) => n.kind === "satellite").map((n) => [n.id, n.label]),
  );
  const entries = new Map(Object.entries(store.materials));
  for (const id of entries.keys())
    if (!satellites.has(id)) satellites.set(id, id);
  const satellite = satellites.has(chosen)
    ? chosen
    : (satellites.keys().next().value ?? "");
  const checked = entries.get(satellite) ?? [];
  const materials = new Map(Object.entries(catalog.storage_materials));
  for (const id of checked) if (!materials.has(id)) materials.set(id, id);
  return (
    <>
      <section
        className="property-section inventory-section"
        aria-label="Stored data by satellite"
      >
        <h3>Stored data by satellite</h3>
        <label>
          Storage host
          <select
            disabled={busy}
            value={store.host ?? ""}
            onChange={(e) => {
              const host = e.target.value;
              if (
                !store.fact_ids.length ||
                confirm("Move stored data and permissions to the selected host?")
              )
                void command({ type: "storage_host", id: asset.id, host });
            }}
          >
            <option value="" disabled>
              Select host
            </option>
            {hosts.map((n) => (
              <option key={n.id} value={n.id}>
                {n.label} · {n.id}
              </option>
            ))}
          </select>
        </label>
        <label>
          Target satellite
          <select
            disabled={!satellites.size || busy}
            value={satellite}
            onChange={(e) => setChosen(e.target.value)}
          >
            {!satellites.size && (
              <option value="">Add a satellite to the DFD</option>
            )}
            {[...satellites].map(([id, name]) => (
              <option key={id} value={id}>
                {name} · {entries.get(id)?.length ?? 0} data types
              </option>
            ))}
          </select>
        </label>
        {Array.from(materials, ([kind, label]) => (
          <label className="public-source-option" key={kind}>
            <input
              type="checkbox"
              disabled={busy || !store.host || !satellite}
              checked={checked.includes(kind)}
              onChange={(e) =>
                void command({
                  type: "storage_material",
                  id: asset.id,
                  satellite,
                  material: kind,
                  enabled: e.target.checked,
                })
              }
            />
            {label}
          </label>
        ))}
      </section>
      <IdList
        title="Read permission"
        label="Role ID allowed to read"
        placeholder="For example: operator"
        description="Applies to all satellite data in this store. Use separate stores when permissions differ."
        values={store.readers}
        busy={busy || !store.host}
        change={(role, enabled) =>
          command({ type: "storage_reader", id: asset.id, role, enabled })
        }
      />
    </>
  );
}
