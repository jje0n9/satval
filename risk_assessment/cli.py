import argparse
import csv
import os as _os
from typing import Dict, List, Tuple

from .config import _DATA_DIR, DEFAULT_FALLBACK_HORIZON_SECONDS
from .graph_summary import build_graph_summary, find_goal_node, write_graph_summary
from .html import _format_metric, save_html_report
from .instantiation import instantiate_path, save_instantiated_path
from .io import (
    load_arcs, load_json_optional, load_nrs, load_time_analysis, load_vertices,
    make_assumed_time_analysis, resolve_time_analysis_path,
)
from .proof import enumerate_proof_scenarios
from .reporting import save_paths_json, scenario_key_for_proof, summarize_path
from .scoring import compute_consequence, compute_path_probability

def main() -> None:
    ap = argparse.ArgumentParser(
        description="Satellite Attack Graph Risk Assessment scalability postprocessor"
    )
    ap.add_argument("--mode", default="graph-summary",
                    choices=["graph-summary", "risk-report", "instantiate"],
                    help="Default is graph-summary. Use risk-report to enumerate proof scenarios, instantiate to expand one saved scenario.")
    ap.add_argument("--vertices",        default="VERTICES.CSV")
    ap.add_argument("--arcs",            default="ARCS.CSV")
    ap.add_argument("--time",            default=None,
                    help="time_analysis.json. If omitted, auto-detect near VERTICES.CSV or use graph-visible fallback.")
    ap.add_argument("--boundary-facts",  default=None,
                    help="input_boundary_facts.json from satval_input_generator")
    ap.add_argument("--boundary-witnesses", default=None,
                    help="input_boundary_witnesses.json from satval_input_generator")
    ap.add_argument("--segment-plan",    default=None,
                    help="input_segment_plan.json from satval_input_generator")
    ap.add_argument("--preprocessing-metadata", default=None,
                    help="input_preprocessing_metadata.json from satval_input_generator")
    ap.add_argument("--summary-out",     default="graph_summary.json",
                    help="Output path for --mode graph-summary")
    ap.add_argument("--nrs",             default=_os.path.join(_DATA_DIR, "nrs_scores.csv"))
    ap.add_argument("--env",             default="med", choices=["high", "med", "low"])
    ap.add_argument("--goal-regex",      default=None)
    ap.add_argument("--goal-impact",     type=float, default=None,
                    help="Explicit consequence value for goal node (e.g. 5). "
                         "If omitted, uses the latest phase-ranked NRS_I in the proof scenario.")
    ap.add_argument("--top-n",           type=int,   default=30)
    ap.add_argument("--max-paths",       type=int,   default=5000)
    ap.add_argument("--max-depth",       type=int,   default=1000)
    ap.add_argument("--default-horizon-seconds", type=float,
                    default=DEFAULT_FALLBACK_HORIZON_SECONDS)
    ap.add_argument("--out",             default="risk_report.html")
    ap.add_argument("--paths-out",       default="paths.json",
                    help="JSON proof-scenario output for --mode risk-report and later instantiate mode.")
    ap.add_argument("--paths",           default="paths.json",
                    help="paths.json input for --mode instantiate")
    ap.add_argument("--instantiate-path", default=None,
                    help="path_id / proof-scenario id to instantiate when --mode instantiate")
    ap.add_argument("--limit",           type=int, default=20,
                    help="Maximum concrete instantiation candidates to return")
    ap.add_argument("--instantiated-out", default=None,
                    help="Output JSON path for --mode instantiate")
    ap.add_argument("--out-format",      default=None, choices=["csv", "html"],
                    help="Output format. Auto-detected from --out extension if omitted.")
    args = ap.parse_args()

    if args.mode == "graph-summary":
        print("[*] Loading graph ...")
        nodes = load_vertices(args.vertices)
        children, parents = load_arcs(args.arcs)
        time_path = resolve_time_analysis_path(args.time, args.vertices)
        time_analysis = load_time_analysis(time_path) if time_path else None
        boundary_facts = load_json_optional(args.boundary_facts)
        boundary_witnesses = load_json_optional(args.boundary_witnesses)
        segment_plan = load_json_optional(args.segment_plan)
        preprocessing_metadata = load_json_optional(args.preprocessing_metadata)
        summary = build_graph_summary(
            nodes=nodes,
            children=children,
            parents=parents,
            goal_regex=args.goal_regex,
            time_analysis=time_analysis,
            boundary_facts=boundary_facts,
            boundary_witnesses=boundary_witnesses,
            segment_plan=segment_plan,
            preprocessing_metadata=preprocessing_metadata,
        )
        write_graph_summary(summary, args.summary_out)
        print(
            "[*] Graph summary: "
            f"nodes={summary['graph']['node_count']} "
            f"edges={summary['graph']['edge_count']} "
            f"density={summary['graph']['density']:.6f} "
            f"goals={len(summary['goal_nodes'])}"
        )
        print(f"[*] Boundary facts: {summary['boundary_facts']['boundary_fact_count']} "
              f"| witnesses: {summary['boundary_witnesses']['witness_count']}")
        print(f"[saved] {args.summary_out}")
        return

    if args.mode == "instantiate":
        if not args.instantiate_path:
            raise SystemExit("--instantiate-path is required when --mode instantiate")
        if not args.boundary_witnesses:
            raise SystemExit("--boundary-witnesses is required when --mode instantiate")
        paths_report = load_json_optional(args.paths)
        if paths_report is None:
            raise SystemExit(f"paths report not found: {args.paths}")
        boundary_witnesses = load_json_optional(args.boundary_witnesses)
        if boundary_witnesses is None:
            raise SystemExit(f"boundary witnesses not found: {args.boundary_witnesses}")
        segment_plan = load_json_optional(args.segment_plan)
        out_path = args.instantiated_out or f"instantiated_path_{args.instantiate_path}.json"
        report = instantiate_path(
            paths_report=paths_report,
            path_id=args.instantiate_path,
            boundary_witnesses=boundary_witnesses,
            segment_plan=segment_plan,
            limit=max(1, args.limit),
        )
        save_instantiated_path(report, out_path)
        print(
            f"[*] Instantiated {args.instantiate_path}: "
            f"status={report['status']} solutions={report['solution_count_returned']}"
        )
        print(f"[saved] {out_path}")
        return

    # Auto-detect output format from extension
    if args.out_format is None:
        if args.out.endswith(".html") or args.out.endswith(".htm"):
            args.out_format = "html"
        else:
            args.out_format = "csv"

    # ── Load ──
    print("[*] Loading graph ...")
    nodes       = load_vertices(args.vertices)
    children, parents = load_arcs(args.arcs)
    nrs         = load_nrs(args.nrs)
    preprocessing_metadata = load_json_optional(args.preprocessing_metadata)
    boundary_witnesses = load_json_optional(args.boundary_witnesses)

    time_path = resolve_time_analysis_path(args.time, args.vertices)
    if time_path:
        print(f"[*] Loading time analysis: {time_path}")
        time_analysis = load_time_analysis(time_path)
    else:
        print("[*] No time analysis found; assuming graph-visible links")
        time_analysis = make_assumed_time_analysis(args.default_horizon_seconds)
    horizon_seconds = time_analysis.horizon_seconds
    if horizon_seconds <= 0:
        print("[ERROR] Cannot compute horizon from time_analysis.json")
        return
    print(f"[*] Analysis horizon = {horizon_seconds:.1f}s ({horizon_seconds/3600:.2f}h)")
    print(f"[*] Links with time data: {len(time_analysis.links)}")

    if args.goal_regex:
        goal_id = find_goal_node(nodes, args.goal_regex)
    else:
        # auto-detect: find node whose label starts with attackGoal
        goal_id = None
        for vid, node in nodes.items():
            if node.label.startswith("attackGoal"):
                goal_id = vid
                break
        # fallback: vertex 1
        if goal_id is None and 1 in nodes:
            goal_id = 1
    if goal_id is None:
        print(f"[ERROR] Goal node not found: {args.goal_regex}")
        return
    print(f"[*] Goal: {nodes[goal_id].label} (id={goal_id})")

    if args.goal_impact is not None:
        print(f"[*] Consequence (fixed): {args.goal_impact}")
    else:
        print("[*] Consequence: latest phase-ranked NRS_I in proof scenario (fallback=1.0)")

    # ── Enumerate paths ──
    print(f"[*] Enumerating proof scenarios (max={args.max_paths}, depth={args.max_depth}) ...")
    raw_proofs = enumerate_proof_scenarios(
        goal_id, nodes, children, args.max_paths, args.max_depth
    )
    print(f"[*] Raw proof scenarios: {len(raw_proofs)}")

    scenario_to_result: Dict[Tuple[Tuple[str, str], ...], Dict] = {}

    # ── Score ──
    results: List[Dict] = []
    for pth in raw_proofs:
        scenario_key = scenario_key_for_proof(pth, nodes, children, goal_id)
        scenario_label = summarize_path(pth, nodes, children)
        temporal_breakdown: List[dict] = []
        p = compute_path_probability(
            pth, nodes, children, nrs, args.env, time_analysis, temporal_breakdown
        )
        c = compute_consequence(pth, nodes, children, nrs, args.env, args.goal_impact)
        candidate = {
            "scenario":        scenario_label,
            "scenario_key":    scenario_key,
            "path":            pth,
            "env":             args.env,
            "horizon_seconds": f"{horizon_seconds:.1f}",
            "P_path":          p,
            "consequence":     c,
            "risk":            p * c,
            "temporal_opportunities": temporal_breakdown,
        }
        current = scenario_to_result.get(scenario_key)
        if current is None or (candidate["risk"], -len(candidate["path"])) > (
            current["risk"], -len(current["path"])
        ):
            scenario_to_result[scenario_key] = candidate

    results = list(scenario_to_result.values())
    print(f"[*] Unique scenarios: {len(results)}")

    results.sort(key=lambda r: r["risk"], reverse=True)

    # ── Console ──
    print()
    print("=" * 120)
    print(f"  Attack Scenario Risk Ranking  [env={args.env}]")
    method = "NRS + assumed graph visibility" if time_analysis.assume_all_visible else "NRS + temporal opportunity (time_analysis.json)"
    print(f"  Horizon={horizon_seconds:.0f}s  |  Method: {method}")
    print("=" * 120)
    print(f"{'Rank':>4}  {'Risk':>12}  {'P(proof)':>12}  {'C':>4}  Scenario")
    print("-" * 120)
    for i, r in enumerate(results[:args.top_n], 1):
        print(f"{i:>4}  {_format_metric(r['risk']):>12}  {_format_metric(r['P_path']):>12}  "
              f"{r['consequence']:>4.1f}  {r['scenario']}")

    # ── Save ──
    if args.out_format == "html":
        save_html_report(results, args.out, args.env, horizon_seconds, args.top_n)
    else:
        out_cols = ["rank", "scenario", "env", "horizon_seconds",
                    "P_path", "consequence", "risk"]
        with open(args.out, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=out_cols)
            w.writeheader()
            for i, r in enumerate(results, 1):
                w.writerow({
                    "rank":            i,
                    "scenario":        r["scenario"],
                    "env":             r["env"],
                    "horizon_seconds": r["horizon_seconds"],
                    "P_path":          _format_metric(r["P_path"], fixed_digits=10),
                    "consequence":     f"{r['consequence']:.1f}",
                    "risk":            _format_metric(r["risk"], fixed_digits=10),
                })

    save_paths_json(
        results,
        nodes,
        children,
        args.paths_out,
        env=args.env,
        horizon_seconds=horizon_seconds,
        raw_path_count=len(raw_proofs),
        unique_scenario_count=len(results),
        top_n=args.top_n,
        max_paths=args.max_paths,
        max_depth=args.max_depth,
        preprocessing_metadata=preprocessing_metadata,
        boundary_witnesses=boundary_witnesses,
    )
    print(f"[saved] {args.paths_out}  ({len(results)} paths)")

    print(f"\n[saved] {args.out}  ({len(results)} scenarios)")


