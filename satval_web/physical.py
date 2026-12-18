"""Computed RF/ISL overlay from the existing generator; never static facts."""
from __future__ import annotations

from collections import defaultdict
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from threading import Lock

import yaml
from satval_input_generator.orekit_runtime import runtime_identity

ROOT = Path(__file__).resolve().parents[1]
LOCK = Lock()


@lru_cache(maxsize=1)
def engine_digest():
    files = [ROOT / "SatVAL_rules.P", Path(__file__),
             *(ROOT / "satval_input_generator").glob("*.py"),
             *(ROOT / "satval_rules").glob("*.py"),
             ROOT / "satval_input_generator/rule_index_SatVAL_rules.json"]
    return hashlib.sha256(b"".join(p.read_bytes() for p in sorted(files))).hexdigest()


def fingerprint(project):
    def canonical(value):
        # JS JSON round-trips 35.0 as 35. These are the same engine input.
        if isinstance(value, dict): return {k: canonical(v) for k, v in value.items()}
        if isinstance(value, list): return [canonical(v) for v in value]
        if isinstance(value, float) and value.is_integer(): return int(value)
        return value
    payload = {"scenario": project.scenario,
               "facts": [s.fact.render() if s.fact else s.source if s.opaque else "" for s in project.statements],
               "engine": engine_digest(), "orbit_runtime": runtime_identity(), "version": 2}
    return hashlib.sha256(json.dumps(canonical(payload), sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def endpoints(project):
    """Mirror rfEndpoint/islEndpoint helper rules, without claiming compromise."""
    rf, isl, children = defaultdict(set), set(), defaultdict(set)
    for s in project.facts:
        f, args = s.fact.predicate, s.fact.arguments
        if f == "componentOf" and len(args) == 2:
            children[args[1]].add(args[0])
        if f == "rfEndpoint" and len(args) == 2:
            rf[args[1]].add(args[0])
        if f in {"hasRFTransmitter", "hasRFReceiver"} and len(args) == 1:
            rf["uplink"].add(args[0]); rf["downlink"].add(args[0])
        if f == "spaceProtocolInfo" and len(args) == 5:
            if args[1] == "isl": isl.add(args[0])
            else: rf[args[1]].add(args[0])
        if f == "networkServiceInfo" and len(args) == 5:
            if args[2] == "isl": isl.add(args[0])
            if args[2] == "rf":
                rf["uplink"].add(args[0]); rf["downlink"].add(args[0])
        if f == "islEndpoint" and len(args) == 1:
            isl.add(args[0])
    return rf, isl, children


def project_links(project, report):
    rf, isl, children = endpoints(project)
    # A channel label alone does not make a component both a transmitter and a
    # receiver. Mirror the role guards in compLinkCapable/6.
    transmitters = {s.fact.arguments[0] for s in project.facts if s.fact.predicate == "hasRFTransmitter"}
    receivers = {s.fact.arguments[0] for s in project.facts if s.fact.predicate == "hasRFReceiver"}
    # A standalone external attacker can be a DFD endpoint itself. Asset regions
    # (especially spacecraft) must resolve to actual communication components.
    actors = {n['id'] for n in project.graph()['nodes'] if n['kind'] == 'attacker'
              and not children[n['id']] and not project.diagram.get('nodes', {}).get(n['id'], {}).get('container')}
    grouped = defaultdict(list)
    for link in report.get("links", []):
        grouped[(link["from"], link["to"], link["direction"])].append(link)
    flows, unmapped = [], []
    for (src, dst, direction), links in sorted(grouped.items()):
        eligible = isl if direction == "isl" else rf[direction]
        sources, targets = sorted(children[src] & eligible), sorted(children[dst] & eligible)
        if direction != "isl":
            sources = [node for node in sources if node in transmitters]
            targets = [node for node in targets if node in receivers]
        component_level = bool(sources and targets)
        if not sources and src in actors and direction != 'isl':
            sources = [src]
        if not targets and dst in actors and direction != 'isl':
            targets = [dst]
        quality = "frame" if any(link["quality"] == "frame" for link in links) else "phys"
        preferred = next(link for link in links if link["quality"] == quality)
        evidence = {"facts": [link["link"] + "." for link in links], "windows": preferred.get("windows", []),
                    "total_passes": preferred.get("total_passes", 0)}
        if not sources or not targets:
            unmapped.append({"source_host": src, "target_host": dst, "direction": direction,
                             "kind": "isl" if direction == "isl" else "rf",
                             "missing_hosts": ([src] if not sources else []) + ([dst] if not targets else []),
                             "evidence": evidence})
            continue
        for source, target in ((s, t) for s in sources for t in targets):
            identifier = "physical_" + hashlib.sha256(f"{source}|{target}|{src}|{dst}|{direction}".encode()).hexdigest()[:20]
            flows.append({"id": identifier, "source": source, "target": target, "kind": "isl" if direction == "isl" else "rf",
                          "origin": "computed", "arguments": [], "direction": direction,
                          "label": {"uplink": "RF uplink", "downlink": "RF downlink", "isl": "ISL"}.get(direction, direction),
                          "source_host": src, "target_host": dst, "quality": quality, "component_level": component_level,
                          "evidence": evidence,
                          "derived_fact": f"compLinkCapable({source}, {src}, {target}, {dst}, {direction}, {quality})." if component_level else None})
    return {"flows": flows, "unmapped_links": unmapped}


def overlay(project, report):
    return project_links(project, report)["flows"]


def calculate(project, cache_root=None):
    errors = [i for i in project.validate() if i.severity == "error"]
    if errors:
        raise ValueError("Resolve input errors before calculating physical links: " + errors[0].message)
    key = fingerprint(project)
    directory = (Path(cache_root) if cache_root else ROOT / "workspace_data/physical_cache") / key
    with LOCK:
        directory.mkdir(parents=True, exist_ok=True)
        report_path = directory / "input_time_analysis.json"
        done = directory / "complete.json"
        if not done.exists():
            (directory / "static.P").write_text(project.static_text(), encoding="utf-8")
            (directory / "scenario.yaml").write_text(yaml.safe_dump(project.scenario, sort_keys=False, allow_unicode=True), encoding="utf-8")
            command = [sys.executable, "-m", "satval_input_generator", "--static", str(directory / "static.P"),
                       "--scenario", str(directory / "scenario.yaml"), "--rules", str(ROOT / "SatVAL_rules.P"), "--out", str(directory / "input.P")]
            try:
                result = subprocess.run(command, cwd=ROOT, env={**os.environ, "PYTHONUTF8": "1"}, capture_output=True, text=True, encoding="utf-8", timeout=120)
            except subprocess.TimeoutExpired as exc:
                raise ValueError("Physical-link calculation timed out. Shorten the period or reduce the sample count.") from exc
            (directory / "run.log").write_text(result.stdout + result.stderr, encoding="utf-8")
            if result.returncode:
                details = next((line for line in reversed(result.stderr.splitlines())
                                if line.startswith(('ValueError:', 'RuntimeError:'))), '')
                raise ValueError("Physical-link calculation failed. Check analysis time, TLE, and Orekit data settings. " + details)
            report = json.loads(report_path.read_text(encoding="utf-8"))
            done.write_text(json.dumps({"fingerprint": key}), encoding="utf-8")
        else:
            report = json.loads(report_path.read_text(encoding="utf-8"))
    return {"fingerprint": key, **project_links(project, report), "period": report.get("period"),
            "orbit_engine": report.get("orbit_engine"),
            "rf_pointing": report.get("rf_pointing"),
            "step_seconds": report.get("step_s"), "host_link_count": len({(l["from"], l["to"], l["direction"]) for l in report.get("links", [])}),
            "temporal_crosslink_steps": report.get("temporal_crosslink_steps", [])}
