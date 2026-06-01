import math
import re
from typing import Dict, List

def mean(xs: List[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def std(xs: List[float]) -> float:
    # LEGACY/UNUSED: retained for older report variants that showed stddev.
    if len(xs) <= 1:
        return 0.0
    m = mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


# ─────────────────────────────────────────────
# HTML Report
# ─────────────────────────────────────────────

def _html_escape(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _format_metric(value: float, fixed_digits: int = 6) -> str:
    """Format risk/probability values without hiding tiny non-zero scores."""
    value = float(value)
    if value == 0.0:
        return f"{0.0:.{fixed_digits}f}"
    abs_value = abs(value)
    if abs_value < 10 ** -fixed_digits or abs_value >= 1_000_000:
        return f"{value:.3e}"
    return f"{value:.{fixed_digits}f}"


def _format_scenario_html(scenario: str) -> str:
    """Format a scenario string as HTML and highlight SPARTA tags."""
    steps = [s.strip() for s in scenario.split("->")]
    if len(steps) <= 1:
        return _html_escape(scenario)
    parts = []
    for i, step in enumerate(steps):
        tag_match = re.match(r'^(.+?)\s+\[([A-Z]{2,4}-\d{4}(?:\.\d{2})?)\]$', step)
        if tag_match:
            pred = tag_match.group(1)
            tag  = tag_match.group(2)
            parts.append(
                f'<span class="step">{_html_escape(pred)}'
                f'<span class="sparta-tag">{_html_escape(tag)}</span></span>'
            )
        else:
            parts.append(f'<span class="step">{_html_escape(step)}</span>')
        if i < len(steps) - 1:
            parts.append('<span class="arrow">-&gt;</span>')
    return " ".join(parts)


def _risk_level_class(risk: float, max_risk: float) -> str:
    if max_risk <= 0:
        return "low"
    ratio = risk / max_risk
    if ratio >= 0.7:
        return "critical"
    if ratio >= 0.4:
        return "high"
    if ratio >= 0.15:
        return "medium"
    return "low"


def save_html_report(
    results: List[Dict],
    out_path: str,
    env: str,
    horizon_seconds: float,
    top_n: int,
) -> None:
    """Save the ranked attack scenarios as an HTML report."""
    from datetime import datetime as _dt

    display = results[:top_n]
    total = len(results)
    max_risk = display[0]["risk"] if display else 0.0
    generated = _dt.now().strftime("%Y-%m-%d %H:%M:%S")

    rows_html = []
    for i, r in enumerate(display, 1):
        lvl = _risk_level_class(r["risk"], max_risk)
        scenario_html = _format_scenario_html(r["scenario"])
        pct = (r["risk"] / max_risk * 100) if max_risk > 0 else 0
        rows_html.append(f"""
        <tr class="risk-{lvl}">
          <td class="rank">{i}</td>
          <td class="scenario">{scenario_html}</td>
          <td class="num">{_format_metric(r['P_path'])}</td>
          <td class="num">{r['consequence']:.1f}</td>
          <td class="num risk-val">{_format_metric(r['risk'])}
            <div class="risk-bar"><div class="risk-fill risk-fill-{lvl}" style="width:{pct:.1f}%"></div></div>
          </td>
        </tr>""")

    html = f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Attack Scenario Risk Report</title>
<style>
  :root {{
    --bg: #0f1117;
    --surface: #1a1d27;
    --surface2: #242837;
    --border: #2d3148;
    --text: #e4e6f0;
    --text-dim: #8b8fa8;
    --accent: #6c8aff;
    --critical: #ff4d6a;
    --high: #ff8c42;
    --medium: #ffc857;
    --low: #4ecdc4;
  }}
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{
    font-family: 'Pretendard', -apple-system, 'Segoe UI', sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.6;
    padding: 2rem;
  }}
  .container {{ max-width: 1200px; margin: 0 auto; }}
  header {{
    border-bottom: 1px solid var(--border);
    padding-bottom: 1.5rem;
    margin-bottom: 2rem;
  }}
  h1 {{
    font-size: 1.6rem;
    font-weight: 700;
    margin-bottom: 0.5rem;
  }}
  .meta {{
    display: flex;
    gap: 2rem;
    flex-wrap: wrap;
    color: var(--text-dim);
    font-size: 0.85rem;
  }}
  .meta span {{ display: inline-flex; align-items: center; gap: 0.3rem; }}
  .badge {{
    display: inline-block;
    background: var(--surface2);
    border: 1px solid var(--border);
    border-radius: 4px;
    padding: 0.1rem 0.5rem;
    font-family: monospace;
    font-size: 0.8rem;
    color: var(--accent);
  }}

  /* Summary cards */
  .summary {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
    gap: 1rem;
    margin-bottom: 2rem;
  }}
  .card {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 1rem 1.2rem;
  }}
  .card .label {{ font-size: 0.75rem; color: var(--text-dim); text-transform: uppercase; letter-spacing: 0.05em; }}
  .card .value {{ font-size: 1.5rem; font-weight: 700; margin-top: 0.2rem; font-family: monospace; }}

  /* Table */
  table {{
    width: 100%;
    border-collapse: collapse;
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 8px;
    overflow: hidden;
  }}
  thead th {{
    background: var(--surface2);
    padding: 0.75rem 1rem;
    text-align: left;
    font-size: 0.75rem;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--text-dim);
    border-bottom: 1px solid var(--border);
  }}
  tbody td {{
    padding: 0.7rem 1rem;
    border-bottom: 1px solid var(--border);
    font-size: 0.85rem;
    vertical-align: top;
  }}
  tbody tr:last-child td {{ border-bottom: none; }}
  tbody tr:hover {{ background: var(--surface2); }}

  .rank {{ text-align: center; font-weight: 700; width: 3rem; }}
  .num {{ text-align: right; font-family: monospace; white-space: nowrap; width: 7rem; }}
  .risk-val {{ width: 9rem; }}

  /* Scenario styling */
  .scenario {{ line-height: 1.8; }}
  .step {{
    display: inline-block;
    background: var(--surface2);
    border: 1px solid var(--border);
    border-radius: 4px;
    padding: 0.1rem 0.45rem;
    font-family: monospace;
    font-size: 0.78rem;
    white-space: nowrap;
  }}
  .sparta-tag {{
    display: inline-block;
    background: var(--accent);
    color: var(--bg);
    border-radius: 3px;
    padding: 0 0.35rem;
    margin-left: 0.3rem;
    font-size: 0.65rem;
    font-weight: 700;
    letter-spacing: 0.02em;
    vertical-align: middle;
  }}
  .arrow {{
    color: var(--text-dim);
    margin: 0 0.15rem;
    font-size: 0.8rem;
  }}

  /* Risk bar */
  .risk-bar {{
    height: 3px;
    background: var(--surface2);
    border-radius: 2px;
    margin-top: 0.3rem;
  }}
  .risk-fill {{
    height: 100%;
    border-radius: 2px;
    transition: width 0.3s;
  }}
  .risk-fill-critical {{ background: var(--critical); }}
  .risk-fill-high {{ background: var(--high); }}
  .risk-fill-medium {{ background: var(--medium); }}
  .risk-fill-low {{ background: var(--low); }}

  /* Row level indicator */
  .risk-critical .rank {{ color: var(--critical); }}
  .risk-high .rank {{ color: var(--high); }}
  .risk-medium .rank {{ color: var(--medium); }}
  .risk-low .rank {{ color: var(--low); }}

  footer {{
    margin-top: 2rem;
    padding-top: 1rem;
    border-top: 1px solid var(--border);
    color: var(--text-dim);
    font-size: 0.75rem;
    text-align: center;
  }}

  @media (max-width: 768px) {{
    body {{ padding: 1rem; }}
    .scenario .step {{ font-size: 0.7rem; }}
  }}
</style>
</head>
<body>
<div class="container">
  <header>
    <h1>Attack Scenario Risk Report</h1>
    <div class="meta">
      <span>Environment: <span class="badge">{_html_escape(env)}</span></span>
      <span>Horizon: <span class="badge">{horizon_seconds:.0f}s ({horizon_seconds/3600:.1f}h)</span></span>
      <span>Generated: {generated}</span>
    </div>
  </header>

  <div class="summary">
    <div class="card">
      <div class="label">Total Scenarios</div>
      <div class="value">{total}</div>
    </div>
    <div class="card">
      <div class="label">Showing Top</div>
      <div class="value">{len(display)}</div>
    </div>
    <div class="card">
      <div class="label">Max Risk</div>
      <div class="value" style="color:var(--critical)">{_format_metric(max_risk)}</div>
    </div>
    <div class="card">
      <div class="label">Mean Risk (top {len(display)})</div>
      <div class="value">{_format_metric(mean([r['risk'] for r in display]))}</div>
    </div>
  </div>

  <table>
    <thead>
      <tr>
        <th>Rank</th>
        <th>Scenario (Attack Chain)</th>
        <th>P(proof)</th>
        <th>C</th>
        <th>Risk</th>
      </tr>
    </thead>
    <tbody>
      {"".join(rows_html)}
    </tbody>
  </table>

  <footer>
    Satellite Attack Graph Risk Assessment &mdash; NRS &times; Visibility Model
  </footer>
</div>
</body>
</html>"""

    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)


# ─────────────────────────────────────────────
