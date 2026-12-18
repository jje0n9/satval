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
  const title = ground ? "운용 대상 위성" : "관련 지상국";
  return (
    <section className="property-section mission-relations">
      <h3>{title}</h3>
      <p className="hint">
        운용 관계를 지정합니다. 여러 자산을 선택할 수 있으며 양쪽 영역에 함께
        반영됩니다. 실제 RF 통신 가능성은 시나리오에서 계산합니다.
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
                    <small>자산 종류 확인 필요</small>
                  )}
                </span>
              </label>
            );
          })}
        </div>
        {!candidates.length && (
          <p className="hint">
            {ground ? "위성" : "지상국"} 영역을 추가하면 선택할 수 있습니다.
          </p>
        )}
        <button
          className="full"
          disabled={busy || JSON.stringify([...selected].sort()) === savedKey}
        >
          운용 관계 적용
        </button>
      </form>
    </section>
  );
}
