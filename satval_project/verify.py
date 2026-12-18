"""Reproducible semantic round-trip checks, optionally including Docker MulVAL.

Run: python -m satval_project.verify --with-mulval
All generated artifacts stay in examples/output/project_verification by default.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from dataclasses import asdict
import hashlib
import importlib.metadata
import json
import io
import zipfile
import math
import os
from pathlib import Path
import platform
import subprocess
import sys

from satval_input_generator.scenario import load_scenario
from .model import import_project, load_project
from .prolog import parse_document


ROOT = Path(__file__).resolve().parents[1]
CASES = ("e01_rf_replay_from_scratch", "e02_component_cross_sat_linked")


def checked(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def graph_data(directory: Path) -> tuple[dict, Counter, Counter]:
    with (directory / "VERTICES.CSV").open(encoding="utf-8", newline="") as stream:
        nodes = {row[0]: tuple(row[1:]) for row in csv.reader(stream) if len(row) >= 3}
    with (directory / "ARCS.CSV").open(encoding="utf-8", newline="") as stream:
        edges = Counter((nodes[row[0]], nodes[row[1]], tuple(row[2:])) for row in csv.reader(stream) if len(row) >= 2)
    return nodes, Counter(nodes.values()), edges


def json_file(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def compare_graph_results(original: Path, exported: Path) -> dict:
    left_nodes, left_labels, left_edges = graph_data(original)
    right_nodes, right_labels, right_edges = graph_data(exported)
    checked(left_labels == right_labels and left_edges == right_edges, "Attack graphs differ after input round-trip")
    left, right = json_file(original / "paths.json"), json_file(exported / "paths.json")
    checked(left["enumeration"] == right["enumeration"], "Proof enumeration counts or completeness differ")
    left_paths = {tuple(path["scenario_key"]): path for path in left["paths"]}
    right_paths = {tuple(path["scenario_key"]): path for path in right["paths"]}
    checked(left_paths.keys() == right_paths.keys(), "Reported attack scenarios differ")
    for key, before in left_paths.items():
        after = right_paths[key]
        for metric in ("P_path", "risk", "consequence"):
            checked(math.isclose(before[metric], after[metric], rel_tol=1e-12, abs_tol=1e-15), f"Changed {metric}")
        def proof(path, nodes):
            labels = Counter(nodes[str(node)] for node in path["proof_node_ids"])
            edges = Counter((nodes[str(edge["from"])], nodes[str(edge["to"])]) for edge in path["proof_edges"])
            return labels, edges
        checked(proof(before, left_nodes) == proof(after, right_nodes), "Selected AND/OR proof differs")
    return {"graph_nodes": len(left_nodes), "graph_edges": sum(left_edges.values()),
            "raw_proof_scenarios": left["enumeration"]["raw_proof_scenario_count"],
            "unique_attack_scenarios": len(left_paths), "graph_equal": True, "risk_equal": True}


def run_pipeline(scenario: Path, static: Path, output: Path, full: bool) -> None:
    output.mkdir(parents=True, exist_ok=True)
    command = [sys.executable, "run_pipeline.py", "--scenario", str(scenario),
               "--static", str(static), "--out-dir", str(output), "--skip-graph-pdf"]
    if not full:
        command.extend(["--skip-mulval", "--skip-risk"])
    env = {**os.environ, "PYTHONUTF8": "1"}
    with (output / "run.log").open("w", encoding="utf-8") as log:
        result = subprocess.run(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
    checked(result.returncode == 0, f"Pipeline failed; inspect {output / 'run.log'}")


def editor_roundtrip(source: Path, work: Path):
    """Exercise the same import/edit/physical/export routes used by the browser."""
    from fastapi.testclient import TestClient
    from satval_web.app import create_app
    from .model import Project
    client = TestClient(create_app(work / "saved"))
    def post(path, body):
        response = client.post(path, json=body)
        checked(response.status_code == 200, f"Editor API failed at {path}: {response.text[:400]}")
        return response
    uploaded = [{"name": p.name, "text": p.read_text(encoding="utf-8")} for p in
                [source / "static.P", source / "scenario.yaml", *(ROOT / "tests/fixtures/legacy/common").glob("*.yaml")]]
    current = post('/api/project/import', {"files": uploaded}).json()
    initial_static = current["static_text"]
    def change(operation):
        nonlocal current
        current = post('/api/project/edit', {"project": current["project"], "operation": operation}).json()
    # Move a whole region with its components and change a visible label.
    host = current["graph"]["nodes"][0]
    change({"type": "layout", "spatial": True, "positions": {host["id"]: {"x": host["position"]["x"] + 7, "y": host["position"]["y"] + 9}}})
    change({"type": "update_node", "id": host["id"], "label": "검증용 공격자 표시 이름"})
    flows = current["graph"]["flows"]
    if flows:
        flow = flows[0]
        for protocol in ("verification_protocol", flow["arguments"][0]):
            change({"type": "update_flow", "id": flow["id"], "source": flow["source"], "target": flow["target"],
                    "kind": flow["kind"], "protocol": protocol, "label": "검증용 내부 버스"})
        change({"type": "flow_route", "id": flow["id"], "offset": {"x": 20, "y": -75}})
        original_term = "internalBusConnection(relay_rf_frontend, relay_isl_router, ttc_internal)."
        replacement = "internalBusConnection(relay_rf_frontend, relay_isl_router, verification_protocol)."
    else:
        original_term = "protocolAntiReplay(ttc_rf_frontend_module, uplink, ccsds_tc, weak)."
        replacement = "protocolAntiReplay(ttc_rf_frontend_module, uplink, ccsds_tc, strong)."
    checked(original_term in current["static_text"], "Round-trip fixture term not found")
    preserved_text = current["static_text"]
    change({"type": "static_source", "text": preserved_text.replace(original_term, replacement)})
    checked(replacement in current["static_text"], "Reverse source edit was not applied")
    change({"type": "static_source", "text": preserved_text})
    checked(current["static_text"] == initial_static, "Editing/restoring values altered original static text")
    physical = post('/api/project/physical', {"project": current["project"]}).json()
    checked(any(f["kind"] == "rf" for f in physical["flows"]), "RF overlay is missing")
    if source.name.startswith("e02"):
        checked(any(f["kind"] == "isl" and f["component_level"] for f in physical["flows"]), "Component ISL overlay is missing")
    bundle = post('/api/project/export', {"project": current["project"]}).content
    (work / "editor-export.zip").write_bytes(bundle)
    inputs = work / "inputs"; inputs.mkdir(exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(bundle)) as archive:
        for name in ("static.P", "scenario.yaml", "conversion-report.json"):
            (inputs / name).write_bytes(archive.read(name))
    restored = post('/api/project/import', {"files": [{"name": name, "text": (inputs / name).read_text(encoding="utf-8")} for name in ("static.P", "scenario.yaml")]}).json()
    checked(restored["static_text"] == initial_static, "Static text changed after annotated P import")
    checked(restored["project"]["name"] == current["project"]["name"], "Project display name changed after import")
    checked(restored["graph"] == current["graph"], "DFD assets, flow identities, routing or visual boundaries changed on P round-trip")
    checked(restored["project"]["scenario"] == current["project"]["scenario"], "Editor changed physical settings")
    after = post('/api/project/physical', {"project": restored["project"]}).json()
    checked(after["flows"] == physical["flows"], "Computed RF/ISL evidence changed after reimport")
    checked(after["unmapped_links"] == physical["unmapped_links"], "Unmapped physical link evidence changed after reimport")
    project = Project.from_dict(restored["project"])
    project.save(work / "editor-roundtrip.satval.json")
    return project, {"static": inputs / "static.P", "scenario": inputs / "scenario.yaml"}, {
        "editor_api_roundtrip": True, "dfd_graph_equal": True, "reverse_source_edit_checked": True,
        "computed_overlay_equal": True, "computed_flows": len(physical["flows"]),
        "unmapped_host_links": len(physical["unmapped_links"]),
        "computed_rf_flows": sum(f["kind"] == "rf" for f in physical["flows"]),
        "computed_isl_flows": sum(f["kind"] == "isl" for f in physical["flows"])}


def verify_case(case: str, directory: Path, full: bool, through_editor: bool = False) -> dict:
    source = ROOT / "tests" / "fixtures" / "legacy" / case
    work = directory / case
    work.mkdir(parents=True, exist_ok=True)
    project = import_project(source / "static.P", source / "scenario.yaml")
    checked(not project.validate(), f"Unexpected import diagnostics for {case}")
    project.save(work / "project.satval.json")
    restored = load_project(work / "project.satval.json")
    checked(project.to_dict() == restored.to_dict(), "Project persistence changed model data")
    files = restored.export_inputs(work / "inputs", overwrite=True)
    editor_checks = {}
    if through_editor:
        restored, files, editor_checks = editor_roundtrip(source, work)
    checked(project.static_text() == (source / "static.P").read_text(encoding="utf-8"), "Static text changed")
    checked(asdict(load_scenario(files["scenario"])) == asdict(load_scenario(source / "scenario.yaml")), "Physical configuration changed")
    for kind, static, scenario in (("original", source / "static.P", source / "scenario.yaml"),
                                   ("exported", files["static"], files["scenario"])):
        run_pipeline(scenario, static, work / kind, full)
    def facts(path):
        statements = parse_document(path.read_text(encoding="utf-8"))
        checked(not any(s.opaque for s in statements), f"Unsupported generated facts in {path}")
        return Counter(s.fact.render() for s in statements if s.fact)
    original, exported = work / "original", work / "exported"
    checked(facts(original / "input.P") == facts(exported / "input.P"), "Generated static/dynamic facts differ")
    checked(json_file(original / "input_time_analysis.json") == json_file(exported / "input_time_analysis.json"), "RF/time evidence differs")
    result = {"case": case, "model_nodes": len(project.graph()["nodes"]), "declared_flows": len(project.graph()["flows"]),
              "project_equal": True, "static_equal": True, "scenario_equal": True,
              "generated_facts_equal": True, "time_evidence_equal": True}
    result.update(editor_checks)
    if full:
        for directory in (original,exported):
            checked((directory/'running_rules.P').read_text(encoding='utf-8') == (ROOT/'SatVAL_rules.P').read_text(encoding='utf-8'),
                    'MulVAL executed a different rule set (e.g. appended default rules)')
        result['executed_rules_match_reviewed_file'] = True
        result.update(compare_graph_results(original, exported))
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--with-mulval", action="store_true")
    parser.add_argument("--through-editor", action="store_true", help="Verify browser API edits, physical overlay, and annotated static.P reimport")
    parser.add_argument("--out-dir", type=Path, default=ROOT / "examples/output/project_verification")
    args = parser.parse_args()
    destination = args.out_dir.resolve()
    checked(destination.is_relative_to(ROOT / "examples" / "output"), "Verification output must be inside examples/output (required by the Docker mount)")
    report = {"baseline_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
              "python": platform.python_version(), "mode": "full_pipeline" if args.with_mulval else "preprocessing",
              "rules_sha256": hashlib.sha256((ROOT / "SatVAL_rules.P").read_bytes()).hexdigest(),
              "packages": {name: importlib.metadata.version(name) for name in ("PyYAML", "orekit-jpype", "JPype1", "jdk4py", "numpy")}, "cases": []}
    if args.with_mulval:
        report["docker_image"] = json.loads(subprocess.check_output(
            ["docker", "image", "inspect", "wilbercui/mulval", "--format", "{{json .RepoDigests}}"], text=True))
    for case in CASES:
        print(f"Verifying {case} ...", flush=True)
        report["cases"].append(verify_case(case, destination, args.with_mulval, args.through_editor))
    report["passed"] = True
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "verification.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
