import { useState } from "react";
import { Plus, X } from "lucide-react";
import type { Dict } from "./types";
import DateTimeField from "./DateTimeField";
import { utcParts } from "./datetime";
import AntennaFields from "./AntennaFields";

type Field = [
  string,
  string,
  ("number" | "text" | "list" | "multiline" | "bool" | "datetime")?,
];
type Group = [string, Field[]];
const f = (path: string, label: string, type: Field[2] = "number"): Field => [
  path,
  label,
  type,
];
const rx = (prefix: string, lists = false): Field[] => [
  f(`${prefix}.antenna_gain_dbi`, "Antenna gain (dBi)"),
  f(`${prefix}.bandwidth_hz`, "Bandwidth (Hz)"),
  f(`${prefix}.noise_figure_db`, "Noise figure (dB)"),
  f(`${prefix}.required_snr_db`, "Required SNR (dB)"),
  f(`${prefix}.required_cn0_dbhz`, "Required C/N₀ (dBHz)"),
  f(
    `${prefix}.${lists ? "modulations" : "modulation"}`,
    "Modulation",
    lists ? "list" : "text",
  ),
  f(
    `${prefix}.${lists ? "waveforms" : "waveform"}`,
    "Waveform",
    lists ? "list" : "text",
  ),
];
const tx = (prefix: string, lists = false): Field[] => [
  f(`${prefix}.power_w`, "Transmit power (W)"),
  f(`${prefix}.antenna_gain_dbi`, "Antenna gain (dBi)"),
  f(`${prefix}.bandwidth_hz`, "Bandwidth (Hz)"),
  f(
    `${prefix}.${lists ? "modulations" : "modulation"}`,
    "Modulation",
    lists ? "list" : "text",
  ),
  f(
    `${prefix}.${lists ? "waveforms" : "waveform"}`,
    "Waveform",
    lists ? "list" : "text",
  ),
];
export function physicalGroups(kind: string): Group[] {
  if (kind === "satellite")
    return [
      [
        "orbit · TLE",
        [
          f("orbit.tle.name", "Satellite name", "text"),
          f("orbit.tle.line1", "TLE Line 1", "multiline"),
          f("orbit.tle.line2", "TLE Line 2", "multiline"),
        ],
      ],
      [
        "Satellite settings",
        [
          f("role", "Role (normal / attacker)", "text"),
          f("trust_domain", "Trust domain", "text"),
          f(
            "modeling.asset_scope",
            "Asset scope (detailed / boundary_only)",
            "text",
          ),
          f("modeling.role", "Modeling role", "text"),
        ],
      ],
      [
        "Uplink reception",
        [
          f("rf.uplink_freq", "Frequency name", "text"),
          ...rx("rf.uplink_rx", true),
        ],
      ],
      [
        "Downlink transmission",
        [
          f("rf.downlink_freq", "Frequency name", "text"),
          ...tx("rf.downlink_tx", true),
        ],
      ],
      [
        "Uplink transmission",
        [f("rf.uplink_tx.freq", "Frequency name", "text"), ...tx("rf.uplink_tx")],
      ],
      [
        "Inter-satellite communication · ISL",
        [
          f("isl.frame_class", "Frame Type", "text"),
          f("isl.protocol", "Protocol", "text"),
          f("isl.auth_domain", "Authentication domain", "text"),
          f("isl.role", "Role", "text"),
        ],
      ],
    ];
  return [
    [
      "Geographic coordinates",
      [
        f("location.lat_deg", "Latitude (°)"),
        f("location.lon_deg", "Longitude (°)"),
        f("location.alt_m", "Altitude (m)"),
      ],
    ],
    ...(kind === "attacker"
      ? [
          [
            "Visibility constraints",
            [
              f("constraints.min_elev_att_to_sat_deg", "Attacker minimum elevation (°)"),
              f("constraints.min_elev_gs_to_sat_deg", "Ground-station minimum elevation (°)"),
            ],
          ] as Group,
        ]
      : []),
    [
      "Uplink transmission",
      [
        f("rf.uplink_tx.freq", "Frequency name", "text"),
        ...tx("rf.uplink_tx", kind === "ground_station"),
      ],
    ],
    [
      "Downlink reception",
      [
        ...(kind === "attacker"
          ? [f("rf.downlink_rx.freq", "Frequency name", "text")]
          : []),
        ...rx("rf.downlink_rx", kind === "ground_station"),
      ],
    ],
    ...(kind === "attacker"
      ? [
          [
            "Downlink transmission",
            [
              f("rf.downlink_tx.freq", "Frequency name", "text"),
              ...tx("rf.downlink_tx"),
            ],
          ] as Group,
        ]
      : []),
  ];
}
const scenarioGroups: Group[] = [
  [
    "Analysis period · UTC",
    [
      f("time.start_utc", "Start time", "datetime"),
      f("time.end_utc", "End time", "datetime"),
      f("time.step_seconds", "Sample interval (seconds)"),
    ],
  ],
  [
    "RF link constraints",
    [
      f("rf_constraints.gs_sidelobe_loss_db", "Ground-station sidelobe loss (dB)"),
      f("rf_constraints.gs_att_max_range_km", "Maximum ground-station attack distance (km)"),
      f(
        "rf_constraints.require_both_los_for_gs_att_links",
        "Require simultaneous satellite visibility",
        "bool",
      ),
    ],
  ],
  [
    "Ground-station attack constraints · override common RF values when set",
    [
      f(
        "rf_constraints.ground_station_attack.sidelobe_loss_db",
        "Sidelobe loss (dB)",
      ),
      f("rf_constraints.ground_station_attack.max_range_km", "Maximum distance (km)"),
      f(
        "rf_constraints.ground_station_attack.require_satellite_visibility_gate",
        "Require satellite visibility",
        "bool",
      ),
    ],
  ],
  [
    "ISL link constraints",
    [
      f("isl_constraints.max_isl_range_km", "Maximum distance (km)"),
      f("isl_constraints.max_range_km", "Alternate maximum distance (km; overrides when set)"),
      f("isl_constraints.check_earth_los", "Earth-occlusion check", "bool"),
    ],
  ],
];
const get = (object: Dict, path: string): any =>
  path.split(".").reduce((value, key) => value?.[key], object);
function set(object: Dict, path: string, value: unknown) {
  const result = structuredClone(object);
  const parts = path.split(".");
  let current = result;
  for (const key of parts.slice(0, -1)) {
    if (!current[key] || typeof current[key] !== "object") current[key] = {};
    current = current[key];
  }
  if (value === undefined) delete current[parts.at(-1)!];
  else current[parts.at(-1)!] = value;
  return result;
}

export function SettingsForm({
  initial,
  kind,
  onSave,
  busy,
  targets = [],
}: {
  initial: Dict;
  kind: string;
  onSave: (value: Dict) => Promise<boolean>;
  busy: boolean;
  targets?: { id: string; label: string }[];
}) {
  const [data, setData] = useState<Dict>(() => structuredClone(initial));
  const [freqs, setFreqs] = useState<[string, string][]>(() =>
    Object.entries(initial.frequency_map || {}).map(([k, v]) => [k, String(v)]),
  );
  const [error, setError] = useState("");
  const scenario = kind === "scenario";
  return (
    <form
      className="settings-form"
      onSubmit={async (e) => {
        e.preventDefault();
        setError("");
        const next = structuredClone(data);
        if (scenario) {
          const start = next.time?.start_utc,
            end = next.time?.end_utc;
          if ((start && !utcParts(start)) || (end && !utcParts(end))) {
            setError("Reselect the analysis start and end dates from the calendar.");
            return;
          }
          if (start && end && Date.parse(end) <= Date.parse(start)) {
            setError("The end time must be after the start time.");
            return;
          }
          if (
            freqs.some(([k, v]) => !k || !v || !Number.isFinite(Number(v))) ||
            new Set(freqs.map(([k]) => k)).size !== freqs.length
          ) {
            setError("The frequency name must be unique and have an Hz value.");
            return;
          }
          next.frequency_map = Object.fromEntries(
            freqs.map(([k, v]) => [k, Number(v)]),
          );
        }
        await onSave(next);
      }}
    >
      <p className="hint">
        {scenario
          ? "Select the date in the calendar and hour, minute, and second for time. All times use UTC."
          : "Blank values remain unspecified. Separate list values with commas."}
      </p>
      {!scenario && (
        <AntennaFields
          value={data.rf?.antenna}
          satellite={kind === "satellite"}
          targets={targets}
          busy={busy}
          onChange={(value) => setData((old) => set(old, "rf.antenna", value))}
        />
      )}
      {(scenario ? scenarioGroups : physicalGroups(kind)).map(
        ([title, fields], index) => (
          <details key={title} open={index === 0} className="field-group">
            <summary>{title}</summary>
            <div className="field-grid">
              {fields.map(([path, label, type]) => {
                const alias = type === "list" ? path.replace(/s$/, "") : path;
                const value = get(data, path) ?? get(data, alias);
                const update = (text: string) =>
                  setData((old) => {
                    const next = set(
                      old,
                      path,
                      text === ""
                        ? undefined
                        : type === "number"
                          ? Number(text)
                          : type === "bool"
                            ? text === "true"
                            : type === "list"
                              ? text
                                  .split(",")
                                  .map((s) => s.trim())
                                  .filter(Boolean)
                              : text,
                    );
                    return type === "list" ? set(next, alias, undefined) : next;
                  });
                if (type === "datetime")
                  return (
                    <DateTimeField
                      key={path}
                      label={label}
                      value={value}
                      onChange={update}
                      disabled={busy}
                    />
                  );
                return (
                  <label
                    key={path}
                    className={type === "multiline" ? "wide" : ""}
                  >
                    {label}
                    {type === "bool" ? (
                      <select
                        aria-label={label}
                        value={value === undefined ? "" : String(value)}
                        onChange={(e) => update(e.target.value)}
                      >
                        <option value="">Not specified (engine default)</option>
                        <option value="true">Used</option>
                        <option value="false">Not used</option>
                      </select>
                    ) : type === "multiline" ? (
                      <textarea
                        aria-label={label}
                        rows={3}
                        value={value ?? ""}
                        onChange={(e) => update(e.target.value)}
                      />
                    ) : (
                      <input
                        aria-label={label}
                        type={type === "number" ? "number" : "text"}
                        step="any"
                        value={
                          Array.isArray(value)
                            ? value.join(", ")
                            : (value ?? "")
                        }
                        onChange={(e) => update(e.target.value)}
                      />
                    )}
                  </label>
                );
              })}
            </div>
          </details>
        ),
      )}
      {scenario && (
        <section className="frequency-section">
          <h3>Frequency list</h3>
          <p className="hint">Enter the same frequency name used by the equipment.</p>
          {freqs.map(([name, value], i) => (
            <div className="freq-row" key={i}>
              <input
                aria-label={`Frequency name ${i + 1}`}
                placeholder="KU_up"
                value={name}
                onChange={(e) =>
                  setFreqs((old) =>
                    old.map((r, j) => (i === j ? [e.target.value, r[1]] : r)),
                  )
                }
              />
              <input
                type="number"
                step="any"
                aria-label={`Frequency Hz ${i + 1}`}
                placeholder="Hz"
                value={value}
                onChange={(e) =>
                  setFreqs((old) =>
                    old.map((r, j) => (i === j ? [r[0], e.target.value] : r)),
                  )
                }
              />
              <button
                type="button"
                className="icon-button"
                aria-label="Delete frequency"
                onClick={() => setFreqs((old) => old.filter((_, j) => i !== j))}
              >
                <X size={15} />
              </button>
            </div>
          ))}
          <button
            type="button"
            className="text-button"
            onClick={() => setFreqs([...freqs, ["", ""]])}
          >
            <Plus size={14} />
            Add frequency
          </button>
        </section>
      )}
      {error && <p className="form-error">{error}</p>}
      <div className="form-footer">
        <button className="primary" disabled={busy}>
          Apply settings
        </button>
      </div>
    </form>
  );
}
