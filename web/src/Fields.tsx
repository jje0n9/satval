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
  f(`${prefix}.antenna_gain_dbi`, "안테나 이득 (dBi)"),
  f(`${prefix}.bandwidth_hz`, "대역폭 (Hz)"),
  f(`${prefix}.noise_figure_db`, "잡음 지수 (dB)"),
  f(`${prefix}.required_snr_db`, "요구 SNR (dB)"),
  f(`${prefix}.required_cn0_dbhz`, "요구 C/N₀ (dBHz)"),
  f(
    `${prefix}.${lists ? "modulations" : "modulation"}`,
    "변조 방식",
    lists ? "list" : "text",
  ),
  f(
    `${prefix}.${lists ? "waveforms" : "waveform"}`,
    "파형",
    lists ? "list" : "text",
  ),
];
const tx = (prefix: string, lists = false): Field[] => [
  f(`${prefix}.power_w`, "송신 전력 (W)"),
  f(`${prefix}.antenna_gain_dbi`, "안테나 이득 (dBi)"),
  f(`${prefix}.bandwidth_hz`, "대역폭 (Hz)"),
  f(
    `${prefix}.${lists ? "modulations" : "modulation"}`,
    "변조 방식",
    lists ? "list" : "text",
  ),
  f(
    `${prefix}.${lists ? "waveforms" : "waveform"}`,
    "파형",
    lists ? "list" : "text",
  ),
];
export function physicalGroups(kind: string): Group[] {
  if (kind === "satellite")
    return [
      [
        "궤도 · TLE",
        [
          f("orbit.tle.name", "위성 이름", "text"),
          f("orbit.tle.line1", "TLE Line 1", "multiline"),
          f("orbit.tle.line2", "TLE Line 2", "multiline"),
        ],
      ],
      [
        "위성 설정",
        [
          f("role", "역할 (normal / attacker)", "text"),
          f("trust_domain", "신뢰 도메인", "text"),
          f(
            "modeling.asset_scope",
            "자산 범위 (detailed / boundary_only)",
            "text",
          ),
          f("modeling.role", "모델링 역할", "text"),
        ],
      ],
      [
        "업링크 수신",
        [
          f("rf.uplink_freq", "주파수 이름", "text"),
          ...rx("rf.uplink_rx", true),
        ],
      ],
      [
        "다운링크 송신",
        [
          f("rf.downlink_freq", "주파수 이름", "text"),
          ...tx("rf.downlink_tx", true),
        ],
      ],
      [
        "업링크 송신",
        [f("rf.uplink_tx.freq", "주파수 이름", "text"), ...tx("rf.uplink_tx")],
      ],
      [
        "위성 간 통신 · ISL",
        [
          f("isl.frame_class", "프레임 종류", "text"),
          f("isl.protocol", "프로토콜", "text"),
          f("isl.auth_domain", "인증 도메인", "text"),
          f("isl.role", "역할", "text"),
        ],
      ],
    ];
  return [
    [
      "지리 좌표",
      [
        f("location.lat_deg", "위도 (°)"),
        f("location.lon_deg", "경도 (°)"),
        f("location.alt_m", "고도 (m)"),
      ],
    ],
    ...(kind === "attacker"
      ? [
          [
            "가시성 제약",
            [
              f("constraints.min_elev_att_to_sat_deg", "공격자 최소 앙각 (°)"),
              f("constraints.min_elev_gs_to_sat_deg", "지상국 최소 앙각 (°)"),
            ],
          ] as Group,
        ]
      : []),
    [
      "업링크 송신",
      [
        f("rf.uplink_tx.freq", "주파수 이름", "text"),
        ...tx("rf.uplink_tx", kind === "ground_station"),
      ],
    ],
    [
      "다운링크 수신",
      [
        ...(kind === "attacker"
          ? [f("rf.downlink_rx.freq", "주파수 이름", "text")]
          : []),
        ...rx("rf.downlink_rx", kind === "ground_station"),
      ],
    ],
    ...(kind === "attacker"
      ? [
          [
            "다운링크 송신",
            [
              f("rf.downlink_tx.freq", "주파수 이름", "text"),
              ...tx("rf.downlink_tx"),
            ],
          ] as Group,
        ]
      : []),
  ];
}
const scenarioGroups: Group[] = [
  [
    "분석 시간 · UTC",
    [
      f("time.start_utc", "시작 시각", "datetime"),
      f("time.end_utc", "종료 시각", "datetime"),
      f("time.step_seconds", "샘플 간격 (초)"),
    ],
  ],
  [
    "RF 연결 제약",
    [
      f("rf_constraints.gs_sidelobe_loss_db", "지상국 사이드로브 손실 (dB)"),
      f("rf_constraints.gs_att_max_range_km", "지상국 공격 최대 거리 (km)"),
      f(
        "rf_constraints.require_both_los_for_gs_att_links",
        "위성 동시 가시성 요구",
        "bool",
      ),
    ],
  ],
  [
    "지상국 공격 제약 · 설정 시 위 RF 값보다 우선",
    [
      f(
        "rf_constraints.ground_station_attack.sidelobe_loss_db",
        "사이드로브 손실 (dB)",
      ),
      f("rf_constraints.ground_station_attack.max_range_km", "최대 거리 (km)"),
      f(
        "rf_constraints.ground_station_attack.require_satellite_visibility_gate",
        "위성 가시성 요구",
        "bool",
      ),
    ],
  ],
  [
    "ISL 연결 제약",
    [
      f("isl_constraints.max_isl_range_km", "최대 거리 (km)"),
      f("isl_constraints.max_range_km", "최대 거리 별칭 (설정 시 우선, km)"),
      f("isl_constraints.check_earth_los", "지구 차폐 검사", "bool"),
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
            setError("분석 시작·종료 날짜를 달력에서 다시 선택해 주세요.");
            return;
          }
          if (start && end && Date.parse(end) <= Date.parse(start)) {
            setError("종료 시각은 시작 시각보다 뒤여야 합니다.");
            return;
          }
          if (
            freqs.some(([k, v]) => !k || !v || !Number.isFinite(Number(v))) ||
            new Set(freqs.map(([k]) => k)).size !== freqs.length
          ) {
            setError("주파수 이름은 고유해야 하며 Hz 값이 필요합니다.");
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
          ? "날짜는 달력에서, 시간은 시·분·초로 선택하세요. 모든 시각은 UTC 기준입니다."
          : "빈 값은 미지정으로 저장됩니다. 목록 값은 쉼표로 구분하세요."}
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
                        <option value="">미지정 (엔진 기본값)</option>
                        <option value="true">사용</option>
                        <option value="false">사용 안 함</option>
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
          <h3>주파수 목록</h3>
          <p className="hint">장비의 ‘주파수 이름’과 동일하게 입력하세요.</p>
          {freqs.map(([name, value], i) => (
            <div className="freq-row" key={i}>
              <input
                aria-label={`주파수 이름 ${i + 1}`}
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
                aria-label={`주파수 Hz ${i + 1}`}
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
                aria-label="주파수 삭제"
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
            주파수 추가
          </button>
        </section>
      )}
      {error && <p className="form-error">{error}</p>}
      <div className="form-footer">
        <button className="primary" disabled={busy}>
          설정 적용
        </button>
      </div>
    </form>
  );
}
