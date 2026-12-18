import type { Dict } from "./types";

export default function PointingNotice({ report }: { report?: Dict }) {
  if (!report) return null;
  const enabled = report.hosts.filter((h: Dict) => h.antenna);
  return (
    <details className="physical-notices">
      <summary>
        RF antenna pointing:{" "}
        {report.enabled
          ? `${enabled.length} assets enabled`
          : "Unchecked · use existing gain"}
      </summary>
      <p>
        Applies to RF transmission and reception. ISL still uses range, Earth occlusion, and profile
        checks. Operating modes, equipment schedules, and eclipse policies are not checked.
      </p>
      {report.hosts.map((h: Dict) => (
        <p key={h.id}>
          <strong>{h.id}</strong>:{" "}
          {h.antenna
            ? `${h.antenna.mode === "nadir" ? "Earth-facing (+Z axis)" : `Ideal target tracking → ${h.antenna.target_id}`} · beamwidth ${h.antenna.beamwidth_deg}° · maximum attenuation ${h.antenna.max_loss_db} dB (simplified pattern assumption)`
            : "Pointing not checked"}
        </p>
      ))}
      {report.enabled && (
        <>
          <p>
            These time samples satisfy the existing visibility and frequency checks.
            Blocked by pointing means antenna attenuation reduced the link margin below 3 dB.
            This count is not a count of attack paths.
          </p>
          {report.links.length ? (
            report.links.map((l: Dict) => (
              <p key={`${l.source}/${l.target}/${l.channel}`}>
                {l.source} → {l.target} ·{" "}
                {l.channel === "uplink" ? "Uplink" : "Downlink"}:{" "}
                {l.evaluated_samples} samples, blocked by pointing:{" "}
                {l.blocked_by_pointing_samples} · attenuation{" "}
                {l.min_loss_db.toFixed(1)}–{l.max_loss_db.toFixed(1)} dB · margin{" "}
                {l.min_margin_db.toFixed(1)}–{l.max_margin_db.toFixed(1)} dB
              </p>
            ))
          ) : (
            <p>
              No RF samples were evaluated for pointing. Check the communication scope of the goal,
              location, frequency, RF inputs, and visibility.
            </p>
          )}
        </>
      )}
    </details>
  );
}
