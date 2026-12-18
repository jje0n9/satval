import { useState } from "react";

type Criticality = "high" | "med" | "low";
interface ReviewPath {
  id: string;
  steps: {id: string; weights: Record<Criticality, number> | null}[];
  coverage: {covered: number; horizon: number} | null;
  issues: string[];
}
export interface PriorityReviewData {
  goal: string;
  impact: Record<string, number> | null;
  paths: ReviewPath[];
  without_entry: number;
  message: string | null;
}
const format = (value: number) => Number(value.toPrecision(7)).toString();

export function PriorityReview({report}: {report?: PriorityReviewData}) {
  const [env, setEnv] = useState<Criticality>("med");
  const [assessed, setAssessed] = useState("");
  const [reference, setReference] = useState("");
  if (!report) return <p>This result has no path-scoring inputs. Recalculate with the latest server.</p>;
  const catalogImpact = report.impact?.[env + "_I"];
  const impact = catalogImpact ?? (assessed && reference.trim() ? Number(assessed) : null);
  const rows = report.paths.map((path, index) => {
    const coverage = path.coverage;
    const visibility = coverage ? coverage.covered / coverage.horizon : 1;
    const product = path.steps.map(s => s.weights?.[env] ?? NaN).sort((a, b) => a - b)
      .reduce((total, weight) => total * weight, 1);
    const factor = path.issues.length || !Number.isFinite(product) ? null : product * visibility;
    return {path, factor, visibility, number: index + 1};
  }).sort((a, b) => (b.factor ?? -1) - (a.factor ?? -1) || a.path.id.localeCompare(b.path.id));
  const ranked = rows.filter(r => r.factor !== null);
  const ranks = new Map<number, number>();
  ranked.forEach((r, i) => { if (r.factor !== null && !ranks.has(r.factor)) ranks.set(r.factor, i + 1); });
  return <section className="priority-review" aria-label="Path priority">
    <h3>{report.goal} Path priority</h3>
    <p>Compare logical paths with the same entry and goal. Score = goal impact × ∏(step likelihood weight × communication-time fraction).</p>
    {report.message && <p role="status">{report.message}</p>}
    {report.without_entry > 0 && <p>proofs that do not include the selected entry {report.without_entry} were excluded from comparison.</p>}
    {rows.length > 0 && <>
      <label>System criticality <select value={env} onChange={e=>setEnv(e.target.value as Criticality)}>
        <option value="high">High</option><option value="med">Medium</option><option value="low">Low</option>
      </select></label>
      {catalogImpact == null ? <details><summary>Goal impact · {impact == null ? "No evidence entered" : "Project assessment " + impact}</summary>
        <p>This goal has no impact value in the bundled NRS table. Paths to the same goal can still be ranked by the product of their step weights.</p>
        <div className="priority-inputs"><label>Goal impact for review <select value={assessed} onChange={e=>setAssessed(e.target.value)}>
          <option value="">Undetermined</option>{[1,2,3,4,5].map(n=><option key={n}>{n}</option>)}</select></label>
        <label>Impact source and location in document <input value={reference} maxLength={300} onChange={e=>setReference(e.target.value)} /></label></div>
        <small>Enter both a source and a value to use the project assessment while viewing this result.</small>
      </details> : <p>Goal NRS impact {catalogImpact}</p>}
      <p>{ranked.length === 1 && rows.length === 1 ? "Only one path can be compared." :
        ranked.length + " of " + rows.length + " path factors can be compared."}</p>
      <div className="priority-table"><table><thead><tr><th>Rank</th><th>Path and evidence</th><th>Factor within the same goal</th><th>Final score</th></tr></thead>
      <tbody>{rows.map(({path, factor, visibility, number}) => <tr key={path.id}>
        <td>{factor == null ? "Pending" : ranks.get(factor) + "rank"}</td>
        <td><details><summary>path {number}</summary><div><small>{path.id}</small></div>
          {path.steps.map(s => <div key={s.id}>{s.id} · L = {s.weights?.[env] ?? "Undetermined"}</div>)}
          {path.coverage ? <div>Communication time {path.coverage.covered} seconds / Analysis period {path.coverage.horizon} seconds · V = {format(visibility)}</div>
            : !path.issues.length && <div>No required communication window · V = 1</div>}
          {path.issues.map(msg=><div key={msg}>{msg}</div>)}</details></td>
        <td>{factor == null ? "Insufficient evidence" : format(factor)}</td>
        <td>{factor == null ? "Insufficient evidence" : impact == null ? "Goal impact undetermined" : format(factor * impact)}</td>
      </tr>)}</tbody></table></div>
    </>}
  </section>;
}
