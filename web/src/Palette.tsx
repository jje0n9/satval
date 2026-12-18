import { useState } from "react";
import { Plus, Search, Shield } from "lucide-react";
import { AssetIcon } from "./Canvas";
import { KINDS, type Catalog } from "./types";

const groups = {
  basic: "Basic",
  space: "Satellite",
  ground: "Ground station",
  shared: "Common",
};
export default function Palette({
  catalog,
  busy,
  add,
  boundary,
}: {
  catalog: Catalog;
  busy: boolean;
  add: (kind: string) => void;
  boundary: () => void;
}) {
  const [group, setGroup] = useState("space");
  const [query, setQuery] = useState("");
  const basic = Object.fromEntries(
    ["process", "data_store", "external_entity", "attacker"].map((key) => [
      key,
      {
        label: KINDS[key],
        dfd_type: key,
        description: "Basic DFD element with a custom name and properties",
        group: "basic",
      },
    ]),
  );
  const all = {
    ...basic,
    ...Object.fromEntries(
      Object.entries(catalog.component_templates).filter(
        ([, item]) => item.dfd_type !== "data_store",
      ),
    ),
  };
  const search = query.trim().toLocaleLowerCase();
  const items = Object.entries(all).filter(([key, item]) =>
    search
      ? `${key} ${item.label} ${item.description}`
          .toLocaleLowerCase()
          .includes(search)
      : item.group === group,
  );
  return (
    <>
      <div className="library-regions" aria-label="Add area">
        {["satellite", "ground_station"].map((kind) => (
          <button key={kind} disabled={busy} onClick={() => add(kind)}>
            <AssetIcon kind={kind} size={16} />
            {KINDS[kind]} area
            <Plus size={12} />
          </button>
        ))}
        <button disabled={busy} onClick={boundary}>
          <Shield size={16} />
          Trust boundary
          <Plus size={12} />
        </button>
      </div>
      <div className="library-search">
        <Search size={14} />
        <input
          aria-label="Search components"
          placeholder="Search components"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        {query && (
          <button aria-label="Clear search" onClick={() => setQuery("")}>
            ×
          </button>
        )}
      </div>
      <div className="library-tabs" role="tablist" aria-label="Component categories">
        {Object.entries(groups).map(([key, label]) => (
          <button
            key={key}
            role="tab"
            aria-selected={!search && group === key}
            aria-controls="library-components"
            id={`library-${key}`}
            onClick={() => {
              setQuery("");
              setGroup(key);
            }}
          >
            {label}
          </button>
        ))}
      </div>
      <div
        className="library-results"
        id="library-components"
        role="tabpanel"
        aria-label={
          search
            ? "Search results"
            : `${groups[group as keyof typeof groups]} components`
        }
      >
        <span className="eyebrow">
          {search
            ? "Search all"
            : `${groups[group as keyof typeof groups]} components`}{" "}
          <b>{items.length}</b>
        </span>
        {items.map(([kind, item]) => (
          <button
            className="palette-item"
            key={kind}
            disabled={busy}
            title={item.description}
            onClick={() => add(kind)}
          >
            <span>
              <AssetIcon kind={item.dfd_type} size={16} />
            </span>
            <strong>{item.label}</strong>
            <Plus size={12} />
          </button>
        ))}
        {!items.length && <p className="hint">No matching components.</p>}
      </div>
      <div className="palette-help">
        <p>
          Place elements inside an area and connect their handles. Drag an empty boundary region or a flow
          line or label to move it.
        </p>
      </div>
    </>
  );
}
