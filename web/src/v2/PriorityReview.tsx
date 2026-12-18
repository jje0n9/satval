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
  if (!report) return <p>이 계산 결과에 경로 점수 입력이 없습니다. 최신 서버에서 다시 계산해 주세요.</p>;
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
  return <section className="priority-review" aria-label="경로 우선순위">
    <h3>{report.goal} 경로 우선순위</h3>
    <p>같은 시작 요소와 목표를 가진 논리 경로를 비교합니다. 점수는 목표 영향도 × ∏(단계 발생 가능성 가중치 × 통신 시간 비율)입니다.</p>
    {report.message && <p role="status">{report.message}</p>}
    {report.without_entry > 0 && <p>선택한 시작 요소를 거치지 않는 증명 {report.without_entry}개를 비교에서 제외했습니다.</p>}
    {rows.length > 0 && <>
      <label>시스템 중요도 <select value={env} onChange={e=>setEnv(e.target.value as Criticality)}>
        <option value="high">높음</option><option value="med">중간</option><option value="low">낮음</option>
      </select></label>
      {catalogImpact == null ? <details><summary>목표 영향도 · {impact == null ? "근거 미입력" : "프로젝트 평가 " + impact}</summary>
        <p>이 목표는 내장 NRS 표에 영향도 값이 없습니다. 같은 목표에서는 영향도가 공통이므로 단계 가중치의 곱으로 순서를 비교할 수 있습니다.</p>
        <div className="priority-inputs"><label>검토용 목표 영향도 <select value={assessed} onChange={e=>setAssessed(e.target.value)}>
          <option value="">미확정</option>{[1,2,3,4,5].map(n=><option key={n}>{n}</option>)}</select></label>
        <label>영향도 근거 문서와 위치 <input value={reference} maxLength={300} onChange={e=>setReference(e.target.value)} /></label></div>
        <small>문서와 값을 모두 입력하면 이 결과를 보는 동안 프로젝트 평가값으로 적용합니다.</small>
      </details> : <p>목표 NRS 영향도 {catalogImpact}</p>}
      <p>{ranked.length === 1 && rows.length === 1 ? "비교 가능한 경로가 1개입니다." :
        "경로 " + rows.length + "개 중 " + ranked.length + "개의 계수를 비교할 수 있습니다."}</p>
      <div className="priority-table"><table><thead><tr><th>비교 순위</th><th>경로 및 근거</th><th>같은 목표 내 계수</th><th>최종 점수</th></tr></thead>
      <tbody>{rows.map(({path, factor, visibility, number}) => <tr key={path.id}>
        <td>{factor == null ? "보류" : ranks.get(factor) + "위"}</td>
        <td><details><summary>경로 {number}</summary><div><small>{path.id}</small></div>
          {path.steps.map(s => <div key={s.id}>{s.id} · L = {s.weights?.[env] ?? "미확정"}</div>)}
          {path.coverage ? <div>통신 시간 {path.coverage.covered}초 / 분석 기간 {path.coverage.horizon}초 · V = {format(visibility)}</div>
            : !path.issues.length && <div>필요한 통신 구간 없음 · V = 1</div>}
          {path.issues.map(msg=><div key={msg}>{msg}</div>)}</details></td>
        <td>{factor == null ? "근거 부족" : format(factor)}</td>
        <td>{factor == null ? "근거 부족" : impact == null ? "목표 영향도 미확정" : format(factor * impact)}</td>
      </tr>)}</tbody></table></div>
    </>}
  </section>;
}
