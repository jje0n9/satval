import type { Dict } from "./types";

export default function PointingNotice({ report }: { report?: Dict }) {
  if (!report) return null;
  const enabled = report.hosts.filter((h: Dict) => h.antenna);
  return (
    <details className="physical-notices">
      <summary>
        RF 안테나 지향:{" "}
        {report.enabled
          ? `${enabled.length}개 자산에 적용`
          : "미검사 · 기존 이득 사용"}
      </summary>
      <p>
        RF 송신·수신에 적용합니다. ISL은 기존 거리·지구 차폐·프로파일
        검사입니다. 운용 모드·장비 일정·식 기반 정책은 검사하지 않습니다.
      </p>
      {report.hosts.map((h: Dict) => (
        <p key={h.id}>
          <strong>{h.id}</strong>:{" "}
          {h.antenna
            ? `${h.antenna.mode === "nadir" ? "지구 아래 방향 (+Z축)" : `이상적 대상 추적 → ${h.antenna.target_id}`} · 빔 폭 ${h.antenna.beamwidth_deg}° · 최대 감쇠 ${h.antenna.max_loss_db} dB (간이 패턴 가정)`
            : "지향 미검사"}
        </p>
      ))}
      {report.enabled && (
        <>
          <p>
            아래는 가시성·주파수 등 기존 조건을 통과한 시각 표본입니다.
            ‘지향으로 차단’은 안테나 감쇠를 더한 뒤 링크 마진이 3 dB 미만이 된
            표본 수이며, 공격 경로 수가 아닙니다.
          </p>
          {report.links.length ? (
            report.links.map((l: Dict) => (
              <p key={`${l.source}/${l.target}/${l.channel}`}>
                {l.source} → {l.target} ·{" "}
                {l.channel === "uplink" ? "업링크" : "다운링크"}:{" "}
                {l.evaluated_samples}개 중 지향으로 차단{" "}
                {l.blocked_by_pointing_samples}개 · 감쇠{" "}
                {l.min_loss_db.toFixed(1)}–{l.max_loss_db.toFixed(1)} dB · 마진{" "}
                {l.min_margin_db.toFixed(1)}–{l.max_margin_db.toFixed(1)} dB
              </p>
            ))
          ) : (
            <p>
              지향을 평가한 RF 표본이 없습니다. 분석 목표의 통신 범위,
              위치·주파수·RF 입력과 가시성을 확인하세요.
            </p>
          )}
        </>
      )}
    </details>
  );
}
