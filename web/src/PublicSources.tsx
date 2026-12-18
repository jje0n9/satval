import type { Asset, Catalog, Command } from "./types";

export default function PublicSources({
  asset,
  groups,
  command,
  busy,
}: {
  asset: Asset;
  groups: Catalog["public_source_groups"];
  command: Command;
  busy: boolean;
}) {
  const selected = new Set(Object.values(asset.public_sources ?? {}));
  const count = (items: Record<string, string>) =>
    Object.keys(items).filter((kind) => selected.has(kind)).length;
  const checkboxes = (items: Record<string, string>) =>
    Object.entries(items).map(([kind, label]) => (
      <label className="public-source-option" key={kind}>
        <input
          type="checkbox"
          checked={selected.has(kind)}
          disabled={busy}
          onChange={(event) =>
            void command({
              type: "public_source",
              id: asset.id,
              kind,
              enabled: event.target.checked,
            })
          }
        />
        {label}
      </label>
    ));

  return (
    <section className="public-sources" aria-labelledby="public-sources-title">
      <h3 id="public-sources-title">Public material</h3>
      <p className="hint">
        Select information found in public material about this satellite. An unselected item
        means no public evidence has been entered yet.
      </p>
      {groups.map(({ label, items, advanced }) => {
        const advancedCount = advanced ? count(advanced) : 0;
        const total = count(items) + advancedCount;
        return (
          <details className="public-source-group" key={label}>
            <summary>
              {label}
              {total > 0 && <span className="count-pill">{total}selected</span>}
            </summary>
            {checkboxes(items)}
            {advanced && (
              <details className="public-source-advanced">
                <summary>
                  Communication details
                  {advancedCount > 0 && (
                    <span className="count-pill">{advancedCount}selected</span>
                  )}
                </summary>
                {checkboxes(advanced)}
              </details>
            )}
          </details>
        );
      })}
    </section>
  );
}
