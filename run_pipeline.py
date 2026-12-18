#!/usr/bin/env python
"""Run the SatVAL preprocessing, MulVAL, and risk-assessment pipeline."""

from __future__ import annotations

import argparse
import csv
import shlex
import shutil
import subprocess
import sys
import textwrap
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def rel_for_docker(path: Path) -> str:
    return path.resolve().relative_to(ROOT.resolve()).as_posix()


def run_step(name: str, cmd: list[str], cwd: Path = ROOT) -> None:
    print(f"\n[{name}]", flush=True)
    print(" ".join(shlex.quote(part) for part in cmd), flush=True)
    start = time.time()
    result = subprocess.run(cmd, cwd=cwd)
    elapsed = time.time() - start
    if result.returncode != 0:
        raise SystemExit(f"{name} failed with exit code {result.returncode}")
    print(f"[OK] {name} ({elapsed:.1f}s)")


def existing_optional(path: Path) -> Path | None:
    return path if path.exists() else None


def add_optional_file_arg(cmd: list[str], flag: str, path: Path | None) -> None:
    if path is not None and path.exists():
        cmd.extend([flag, str(path)])


def dot_quote(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def wrap_label(value: str, width: int = 46) -> str:
    return "\n".join(textwrap.wrap(value, width=width, break_long_words=False)) or value


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description="Run SatVAL input generation, MulVAL Docker, and risk assessment."
    )
    ap.add_argument(
        "--example",
        choices=["e01_rf_replay_from_scratch", "e02_component_cross_sat_linked"],
        default=None,
        help="Run one bundled example case.",
    )
    ap.add_argument("--scenario", default=None, help="Scenario YAML path.")
    ap.add_argument("--static", default=None, help="Static facts .P path.")
    ap.add_argument("--out-dir", default=None, help="Output directory.")
    ap.add_argument("--rules", default=str(ROOT / "SatVAL_rules.P"))
    ap.add_argument("--input-name", default="input.P")
    ap.add_argument("--contact-index", choices=["all_pairs", "spatial_grid"], default="all_pairs")
    ap.add_argument("--contact-inference", choices=["full", "goal_directed"], default="full")
    ap.add_argument("--contact-hop-bound", type=int, default=None)
    ap.add_argument("--contact-source", default=None)
    ap.add_argument("--contact-target", default=None)
    ap.add_argument("--docker-image", default="wilbercui/mulval")
    ap.add_argument("--graph-args", default="-l")
    ap.add_argument("--mulval-timeout", type=int, default=300)
    ap.add_argument("--skip-mulval", action="store_true")
    ap.add_argument("--skip-risk", action="store_true")
    ap.add_argument("--skip-graph-pdf", action="store_true")
    ap.add_argument("--risk-env", choices=["high", "med", "low"], default="med")
    ap.add_argument("--risk-top-n", type=int, default=30)
    ap.add_argument("--risk-max-paths", type=int, default=5000)
    ap.add_argument("--risk-max-depth", type=int, default=1000)
    ap.add_argument("--risk-report-name", default="risk_report.html")
    return ap.parse_args()


def resolve_paths(args: argparse.Namespace) -> tuple[Path, Path, Path, Path]:
    if args.example:
        case_dir = ROOT / "tests" / "fixtures" / "legacy" / args.example
        scenario = case_dir / "scenario.yaml"
        static = case_dir / "static.P"
        out_dir = Path(args.out_dir) if args.out_dir else ROOT / "examples" / "output" / args.example
    else:
        if not args.scenario or not args.static:
            raise SystemExit("Provide --example or both --scenario and --static.")
        scenario = Path(args.scenario)
        static = Path(args.static)
        out_dir = Path(args.out_dir) if args.out_dir else ROOT / "output"

    rules = Path(args.rules)
    if not rules.is_absolute():
        rules = ROOT / rules
    if not scenario.is_absolute():
        scenario = ROOT / scenario
    if not static.is_absolute():
        static = ROOT / static
    if not out_dir.is_absolute():
        out_dir = ROOT / out_dir

    for label, path in [("scenario", scenario), ("static", static), ("rules", rules)]:
        if not path.exists():
            raise SystemExit(f"{label} file not found: {path}")

    out_dir.mkdir(parents=True, exist_ok=True)
    return scenario, static, rules, out_dir


def run_generator(args: argparse.Namespace, scenario: Path, static: Path, rules: Path, input_path: Path) -> None:
    cmd = [
        sys.executable,
        "-m",
        "satval_input_generator",
        "--scenario",
        str(scenario),
        "--static",
        str(static),
        "--rules",
        str(rules),
        "--out",
        str(input_path),
        "--contact-index",
        args.contact_index,
        "--contact-inference",
        args.contact_inference,
    ]
    if args.contact_hop_bound is not None:
        cmd.extend(["--contact-hop-bound", str(args.contact_hop_bound)])
    if args.contact_source:
        cmd.extend(["--contact-source", args.contact_source])
    if args.contact_target:
        cmd.extend(["--contact-target", args.contact_target])
    run_step("satval_input_generator", cmd)


def run_mulval(args: argparse.Namespace, input_path: Path, rules: Path, out_dir: Path) -> None:
    graph_cmd = (
        f"timeout {int(args.mulval_timeout)} "
        f"graph_gen.sh {shlex.quote('/graphs/' + rel_for_docker(input_path))} "
        f"{args.graph_args} "
        # -a silently adds MulVAL defaults (including write-any-file -> root).
        # The reviewed file is the complete rule set, so select it with -r.
        f"-r {shlex.quote('/graphs/' + rel_for_docker(rules))}"
    )
    cmd = [
        "docker",
        "run",
        "--rm",
        "-v",
        f"{ROOT}:/graphs",
        "-w",
        f"/graphs/{rel_for_docker(out_dir)}",
        args.docker_image,
        "bash",
        "-lc",
        graph_cmd,
    ]
    run_step("mulval", cmd)


def run_graph_pdf(out_dir: Path) -> None:
    dot_exe = shutil.which("dot")
    if dot_exe is None:
        print("[WARN] Graphviz 'dot' not found; skipping AttackGraph.pdf", flush=True)
        return

    vertices = out_dir / "VERTICES.CSV"
    arcs = out_dir / "ARCS.CSV"
    if not vertices.exists() or not arcs.exists():
        raise SystemExit(f"MulVAL outputs not found: {vertices.name}, {arcs.name}")

    nodes: dict[str, tuple[str, str]] = {}
    with vertices.open(newline="", encoding="utf-8") as f:
        for row in csv.reader(f):
            if len(row) < 3:
                continue
            nodes[row[0]] = (row[1], row[2])

    dot_path = out_dir / "AttackGraph.dot"
    pdf_path = out_dir / "AttackGraph.pdf"
    with dot_path.open("w", encoding="utf-8") as f:
        f.write("digraph AttackGraph {\n")
        f.write("  graph [rankdir=TB, overlap=false, splines=true, nodesep=0.35, ranksep=0.55];\n")
        f.write('  node [fontname="Helvetica", fontsize=9, margin=0.08];\n')
        f.write('  edge [color="#6b7280", arrowsize=0.6];\n')
        for node_id, (label, kind) in nodes.items():
            attrs = {
                "label": wrap_label(label),
                "shape": "box",
                "style": "rounded,filled",
                "fillcolor": "#ffffff",
                "color": "#9ca3af",
            }
            if kind == "OR":
                attrs.update({"shape": "ellipse", "fillcolor": "#dbeafe", "color": "#2563eb"})
            elif kind == "AND":
                attrs.update({"shape": "box", "fillcolor": "#fee2e2", "color": "#dc2626"})
            elif kind == "LEAF":
                attrs.update({"shape": "note", "fillcolor": "#dcfce7", "color": "#16a34a"})
            attr_text = ", ".join(f"{key}={dot_quote(value)}" for key, value in attrs.items())
            f.write(f"  n{node_id} [{attr_text}];\n")
        with arcs.open(newline="", encoding="utf-8") as arcs_file:
            for row in csv.reader(arcs_file):
                if len(row) < 2:
                    continue
                if row[0] in nodes and row[1] in nodes:
                    f.write(f"  n{row[0]} -> n{row[1]};\n")
        f.write("}\n")

    cmd = [dot_exe, "-Tpdf", str(dot_path), "-o", str(pdf_path)]
    run_step("attack graph pdf", cmd)


def run_risk_assessment(args: argparse.Namespace, input_path: Path, out_dir: Path) -> None:
    vertices = out_dir / "VERTICES.CSV"
    arcs = out_dir / "ARCS.CSV"
    if not vertices.exists() or not arcs.exists():
        raise SystemExit(f"MulVAL outputs not found: {vertices.name}, {arcs.name}")

    stem = input_path.stem
    time_json = existing_optional(input_path.with_name(stem + "_time_analysis.json"))
    preprocessing_metadata = existing_optional(input_path.with_name(stem + "_preprocessing_metadata.json"))
    boundary_witnesses = existing_optional(input_path.with_name(stem + "_boundary_witnesses.json"))
    segment_plan = existing_optional(input_path.with_name(stem + "_segment_plan.json"))

    graph_cmd = [
        sys.executable,
        "-m",
        "risk_assessment",
        "--mode",
        "graph-summary",
        "--vertices",
        str(vertices),
        "--arcs",
        str(arcs),
        "--summary-out",
        str(out_dir / "graph_summary.json"),
    ]
    add_optional_file_arg(graph_cmd, "--time", time_json)
    add_optional_file_arg(graph_cmd, "--preprocessing-metadata", preprocessing_metadata)
    add_optional_file_arg(graph_cmd, "--boundary-witnesses", boundary_witnesses)
    add_optional_file_arg(graph_cmd, "--segment-plan", segment_plan)
    run_step("risk_assessment graph-summary", graph_cmd)

    risk_cmd = [
        sys.executable,
        "-m",
        "risk_assessment",
        "--mode",
        "risk-report",
        "--vertices",
        str(vertices),
        "--arcs",
        str(arcs),
        "--env",
        args.risk_env,
        "--top-n",
        str(args.risk_top_n),
        "--max-paths",
        str(args.risk_max_paths),
        "--max-depth",
        str(args.risk_max_depth),
        "--out",
        str(out_dir / args.risk_report_name),
        "--paths-out",
        str(out_dir / "paths.json"),
    ]
    add_optional_file_arg(risk_cmd, "--time", time_json)
    add_optional_file_arg(risk_cmd, "--preprocessing-metadata", preprocessing_metadata)
    add_optional_file_arg(risk_cmd, "--boundary-witnesses", boundary_witnesses)
    add_optional_file_arg(risk_cmd, "--segment-plan", segment_plan)
    run_step("risk_assessment risk-report", risk_cmd)


def main() -> None:
    args = parse_args()
    scenario, static, rules, out_dir = resolve_paths(args)
    input_path = out_dir / args.input_name

    run_generator(args, scenario, static, rules, input_path)
    if not args.skip_mulval:
        run_mulval(args, input_path, rules, out_dir)
    if not args.skip_risk:
        run_risk_assessment(args, input_path, out_dir)
    if not args.skip_graph_pdf:
        run_graph_pdf(out_dir)

    print(f"\n[DONE] outputs: {out_dir}")


if __name__ == "__main__":
    main()
