import type { Dict } from "./types";

export default function AntennaFields({
  value,
  satellite,
  targets,
  onChange,
  busy,
}: {
  value?: Dict;
  satellite: boolean;
  targets: { id: string; label: string }[];
  onChange: (value: Dict | undefined) => void;
  busy: boolean;
}) {
  const mode = value?.mode || "none";
  return (
    <details className="field-group" open={mode !== "none"}>
      <summary>RF antenna pointing · optional</summary>
      <p className="hint">
        Reuses the existing orbit, location, and transceiver gains. The RF devices in this area share one
        pointing and beam pattern. This does not apply to ISL.
      </p>
      <label>
        Antenna pointing
        <select
          aria-label="Antenna pointing"
          value={mode}
          disabled={busy}
          onChange={(e) => {
            const mode = e.target.value;
            onChange(
              mode === "none"
                ? undefined
                : {
                    mode,
                    beamwidth_deg: value?.beamwidth_deg ?? 30,
                    max_loss_db: value?.max_loss_db ?? 30,
                    ...(mode === "target"
                      ? { target_id: value?.target_id || "" }
                      : {}),
                  },
            );
          }}
        >
          <option value="none">Use existing gain · do not check pointing</option>
          {satellite && <option value="nadir">Earth-facing (nadir)</option>}
          <option value="target">Track selected target</option>
        </select>
      </label>
      {mode === "target" && (
        <label>
          Target to track
          <select
            aria-label="Antenna tracking target"
            value={value?.target_id || ""}
            disabled={busy}
            required
            onChange={(e) => onChange({ ...value, target_id: e.target.value })}
          >
            <option value="" disabled>
              Select an existing asset
            </option>
            {value?.target_id &&
              !targets.some((t) => t.id === value.target_id) && (
                <option value={value.target_id} disabled>
                  {value.target_id} · Target unavailable
                </option>
              )}
            {targets.map((t) => (
              <option key={t.id} value={t.id}>
                {t.label} · {t.id}
              </option>
            ))}
          </select>
          <span className="hint">
            Assumes ideal tracking of this target throughout the analysis period. The tracked target does not change
            for each peer being evaluated.
          </span>
        </label>
      )}
      {mode === "nadir" && (
        <p className="hint">
          Assumes Orekit NadirPointing and a body +Z antenna. Actual attitude and mounting
          direction have not been measured.
        </p>
      )}
      {mode !== "none" ? (
        <>
          <p className="hint">
            Simplified pattern: beamwidth {value?.beamwidth_deg ?? 30}°, maximum attenuation{" "}
            {value?.max_loss_db ?? 30} dB. defaults are example assumptions, not device specifications.
            A link outside the main beam is allowed if received power is sufficient.
          </p>
          <details>
            <summary>Beam-pattern details</summary>
            <div className="field-grid">
              <label>
                Full half-power beamwidth (°)
                <input
                  aria-label="Full half-power beamwidth"
                  type="number"
                  min="0.001"
                  max="180"
                  step="any"
                  required
                  disabled={busy}
                  value={value?.beamwidth_deg ?? 30}
                  onChange={(e) =>
                    onChange({
                      ...value,
                      beamwidth_deg:
                        e.target.value === "" ? "" : Number(e.target.value),
                    })
                  }
                />
              </label>
              <label>
                maximum attenuation (dB)
                <input
                  aria-label="Maximum antenna attenuation"
                  type="number"
                  min="3"
                  max="120"
                  step="any"
                  required
                  disabled={busy}
                  value={value?.max_loss_db ?? 30}
                  onChange={(e) =>
                    onChange({
                      ...value,
                      max_loss_db:
                        e.target.value === "" ? "" : Number(e.target.value),
                    })
                  }
                />
              </label>
            </div>
            <p className="hint">
              Attenuation from pointing error = min(12 × (error angle / full beamwidth)², maximum
              attenuation). Measured patterns and tracking-rate limits are not included. For a ground-station
              receive antenna, this replaces the fixed attacker-to-ground-station sidelobe loss.
            </p>
          </details>
        </>
      ) : (
        <p className="hint">
          Calculates as before with no new inputs. Skipping pointing checks does not verify an
          isotropic antenna.
        </p>
      )}
    </details>
  );
}
