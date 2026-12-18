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
      <summary>RF 안테나 지향 · 선택 사항</summary>
      <p className="hint">
        기존 궤도·위치와 송수신 이득을 재사용합니다. 이 영역의 RF 장비가 하나의
        지향·빔 패턴을 공유하는 모델입니다. ISL에는 적용되지 않습니다.
      </p>
      <label>
        안테나 방향
        <select
          aria-label="안테나 방향"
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
          <option value="none">기존 이득 사용 · 지향 미검사</option>
          {satellite && <option value="nadir">지구 아래 방향 (Nadir)</option>}
          <option value="target">선택한 대상 추적</option>
        </select>
      </label>
      {mode === "target" && (
        <label>
          추적할 대상
          <select
            aria-label="안테나 추적 대상"
            value={value?.target_id || ""}
            disabled={busy}
            required
            onChange={(e) => onChange({ ...value, target_id: e.target.value })}
          >
            <option value="" disabled>
              기존 자산에서 선택하세요
            </option>
            {value?.target_id &&
              !targets.some((t) => t.id === value.target_id) && (
                <option value={value.target_id} disabled>
                  {value.target_id} · 대상 없음
                </option>
              )}
            {targets.map((t) => (
              <option key={t.id} value={t.id}>
                {t.label} · {t.id}
              </option>
            ))}
          </select>
          <span className="hint">
            분석 기간 내내 이 대상만 이상적으로 추적한다고 가정합니다. 평가하는
            연결 상대마다 추적 대상을 바꾸지 않습니다.
          </span>
        </label>
      )}
      {mode === "nadir" && (
        <p className="hint">
          Orekit NadirPointing과 기체 +Z축 안테나를 가정합니다. 실제 자세·장착
          방향을 측정한 값은 아닙니다.
        </p>
      )}
      {mode !== "none" ? (
        <>
          <p className="hint">
            간이 패턴 가정: 빔 폭 {value?.beamwidth_deg ?? 30}°, 최대 감쇠{" "}
            {value?.max_loss_db ?? 30} dB. 기본값은 예시 가정이며 장비 사양이
            아닙니다. 주 빔 밖에서도 수신 전력이 충분하면 연결을 허용합니다.
          </p>
          <details>
            <summary>빔 패턴 세부 설정</summary>
            <div className="field-grid">
              <label>
                전체 반전력 빔 폭 (°)
                <input
                  aria-label="전체 반전력 빔 폭"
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
                최대 감쇠 (dB)
                <input
                  aria-label="최대 안테나 감쇠"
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
              방향 오차에 따른 감쇠 = min(12 × (오차각 / 전체 빔 폭)², 최대
              감쇠). 실제 측정 패턴·추적 속도 제한은 포함하지 않습니다. 지상국
              수신 안테나에 적용하면 기존 공격자→지상국 고정 부엽 손실을
              대체합니다.
            </p>
          </details>
        </>
      ) : (
        <p className="hint">
          새 입력 없이 기존 방식으로 계산합니다. 지향 미검사는 무지향성 안테나를
          확인했다는 뜻이 아닙니다.
        </p>
      )}
    </details>
  );
}
