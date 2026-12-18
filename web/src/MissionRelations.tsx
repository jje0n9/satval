import { useEffect, useState } from "react";
import type { Asset, Command, View } from "./types";

export default function MissionRelations({
  asset,
  view,
  command,
  busy,
}: {
  asset: Asset;
  view: View;
  command: Command;
  busy: boolean;
}) {
  const ground = asset.kind === "ground_station";
  const opposite = ground ? "satellite" : "ground_station";
  const saved = [
    ...new Set(
      view.graph.relationships
        .filter((r) => (ground ? r.source : r.target) === asset.id)
        .map((r) => (ground ? r.target : r.source)),
    ),
  ].sort();
  const savedKey = JSON.stringify(saved);
  const [selected, setSelected] = useState<string[]>(saved);
  useEffect(() => setSelected(JSON.parse(savedKey)), [savedKey]);
  const candidates = [
    ...new Set([
      ...view.graph.nodes.filter((n) => n.kind === opposite).map((n) => n.id),
      ...saved,
    ]),
  ];
  const title = ground ? "Served satellite" : "Related ground station";
  return (
    <section className="property-section mission-relations">
      <h3>{title}</h3>
      <p className="hint">
        Select operational relationships. You can select multiple assets; the relationship is stored on
        both sides. Actual RF connectivity is calculated from the scenario.
      </p>
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          await command({
            type: "mission_links",
            id: asset.id,
            related_ids: selected,
          });
        }}
      >
        <div className="mission-options" role="group" aria-label={title}>
          {candidates.map((id) => {
            const node = view.graph.nodes.find((n) => n.id === id);
            return (
              <label key={id} className="inline-check mission-option">
                <input
                  type="checkbox"
                  disabled={busy}
                  checked={selected.includes(id)}
                  onChange={(e) =>
                    setSelected((current) =>
                      e.target.checked
                        ? [...current, id]
                        : current.filter((value) => value !== id),
                    )
                  }
                />
                <span>
                  {node?.label || id}
                  <code>{id}</code>
                  {node?.kind !== opposite && (
                    <small>Asset type needs review</small>
                  )}
                </span>
              </label>
            );
          })}
        </div>
        {!candidates.length && (
          <p className="hint">
            Add a {ground ? "satellite" : "ground station"} area to make it selectable.
          </p>
        )}
        <button
          className="full"
          disabled={busy || JSON.stringify([...selected].sort()) === savedKey}
        >
          Apply operational relationships
        </button>
      </form>
    </section>
  );
}
