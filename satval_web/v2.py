"""Local, offline model evaluation. Only server-generated facts reach MulVAL."""
from __future__ import annotations

import csv
from datetime import datetime
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from threading import BoundedSemaphore
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
import yaml

from sparta_rules.audit_v2_ui_contract import FUNC_FIELD
from sparta_rules.static_generator import compute_orbit_calculations, generate_static, goal_term
from satval_input_generator.temporal import build_intervals
from risk_assessment.labels import _sparta_id_from_rule_label
from satval_project.prolog import parse_term
from .analysis import IMAGE
from .priority import review_priority

ROOT = Path(__file__).resolve().parents[1]
RULES = ROOT / "satval_rules_v2.P"
GOALS = {f"IMP-{n:04}" for n in range(7, 15)} | {"EXF-0003.02"}
SLOTS = BoundedSemaphore(2)
router = APIRouter(prefix="/api/v2")


class Inputs(BaseModel):
    system: dict
    settings: dict
    orbit: dict | None = None


@router.get("/schema")
@lru_cache(maxsize=1)
def schema():
    data = json.loads((ROOT / "sparta_rules/v2_property_schema.json").read_text(encoding="utf8"))
    data["func_groups"] = {item: group for group, items in FUNC_FIELD.items() for item in items}
    return data


def mission_contacts(payload, folder):
    """Use DFD RF flows in OFF mode or calculate cooperative contacts in ON mode."""
    radio = [e for e in payload.system.get("flows", []) if e["kind"] in {"uplink", "downlink", "crosslink"}]
    if payload.settings.get("link_mode", "on") == "off":
        links = {}
        for flow in radio:
            medium = flow.get("medium", "rf")
            if medium not in {"rf", "optical"}:
                raise ValueError(f"Unsupported link medium: {flow['id']}")
            links[flow["id"]] = {
                "capabilities": [f"{medium}_signal", f"{medium}_frame"],
                "evidence": {"calculation": "dfd_only_link", "flow": flow["id"]},
            }
        attacker_links = []
        controls = {row["id"]: row["type"] for row in payload.settings.get("attacker", {}).get("initial_control", [])}
        for request in payload.settings.get("attacker_rf_targets", []):
            if not request.get("assumed_reach"):
                continue
            resource, fid = request["resource"], request["flow"]
            flow = next((row for row in radio if row["id"] == fid), None)
            valid = flow is not None and (
                (controls.get(resource) == "rf_receiver" and flow["kind"] in {"uplink", "downlink"}) or
                (controls.get(resource) == "rf_transmitter" and flow["kind"] == "uplink")
            )
            if not valid:
                raise ValueError("For an OFF attacker-contact assumption, select an RF receiver and a DFD uplink or downlink, or an RF transmitter and an uplink.")
            if flow.get("medium", "rf") != "rf":
                raise ValueError("An OFF attacker RF-contact assumption applies only to RF flows.")
            attacker_links.append({"flow": fid, "resource": resource, "capability": "rf_frame",
                                   "evidence": {"calculation": "attacker_off_assumption", "flow": fid, "resource": resource}})
        return {"links": links, "attacker_links": attacker_links}, [
            f"OFF · using {len(links)} DFD RF or optical flows as mission links without contact calculation.",
            f"Attacker frame contacts: {len(attacker_links)}. These are explicit attacker assumptions, not calculated results."]
    orbit = payload.orbit
    if not orbit:
        return {}, ([f"Orbit profile missing · {len(radio)} RF/ISL flows not calculated"] if radio else [])
    if "include" in orbit or any(not isinstance(s, dict) for s in orbit.get("additional_ground_stations", [])):
        raise ValueError("The scenario supports inline equipment settings only.")
    time = orbit["time"]
    a, b = (datetime.fromisoformat(time[k].replace("Z","+00:00")) for k in ("start_utc","end_utc"))
    step = time["step_seconds"]
    if not a.tzinfo or not b.tzinfo or b <= a or isinstance(step,bool) or not isinstance(step,int) or step < 1:
        raise ValueError("A UTC analysis period and a positive whole-number sample interval are required.")
    if (b-a).total_seconds()/step * max(1,len(radio)) > 100000:
        raise ValueError("Shorten the analysis period or increase the sample interval.")
    config = dict(orbit)
    config["entities"] = {**orbit["entities"], "attacker":{"id":"unlocated_actor"}}
    path = folder / "scenario.yaml"
    path.write_text(yaml.safe_dump(config, allow_unicode=True), encoding="utf8")
    # No resource tracking or effect geometry is computed from personal equipment assumptions.
    sats = {s['id'] for s in config['entities']['satellite']}
    stations = {s['id'] for s in [config['entities'].get('ground_station'), *config.get('additional_ground_stations',[])] if s}
    settings = {k:v for k,v in payload.settings.items() if k != "attacker_rf_targets"}
    settings["station_operations"] = [r for r in settings.get("station_operations",[]) if r['station'] in stations and r['satellite'] in sats]
    data = compute_orbit_calculations(payload.system,settings,path)
    return data, [f"{r.get('flow','')} · {r['reason']}" for r in data.get("unresolved",[])]


def ground_contact_report(payload, calculations):
    """Summarize the same sampled mission evidence used to emit link/4."""
    unavailable = {r["flow"]: r["reason"] for r in calculations.get("unresolved", []) if "flow" in r}
    rows = []
    for flow in payload.system.get("flows", []):
        if flow["kind"] not in {"uplink", "downlink", "crosslink"}:
            continue
        fid = flow["id"]
        reason = "dfd_only_link" if payload.settings.get("link_mode", "on") == "off" else unavailable.get(fid) if payload.orbit else "missing_orbit_profile"
        evidence = calculations.get("links", {}).get(fid, {}).get("evidence", {})
        signal = evidence.get("signal_samples_utc", [])
        frames = evidence.get("frame_samples_utc", [])
        samples = frames or signal
        windows = []
        if samples:
            times = [datetime.fromisoformat(t) for t in samples]
            windows = [[a.isoformat(), b.isoformat()] for a, b in
                       build_intervals(times, payload.orbit["time"]["step_seconds"])]
        rows.append({"flow": fid, "reason": reason, "signal_count": len(signal),
                     "frame_count": len(frames), "windows": windows})
    return rows


def inputs(payload, folder):
    if not set(payload.settings) <= {"attacker", "entry_points", "initial_modes","goal","station_operations","events","attacker_rf_targets","link_mode"}:
        raise ValueError("Unsupported scenario input.")
    if payload.settings.get("link_mode", "on") not in {"on", "off"}:
        raise ValueError("Link verification mode must be ON or OFF.")
    if payload.settings.get("link_mode") == "off" and any(
        not isinstance(row.get("basis"), str) or not row["basis"].strip()
        for row in payload.settings.get("events", [])
    ):
        raise ValueError("An OFF event assumption requires a verifiable source citation.")
    goal = payload.settings.get("goal", {})
    if goal.get("technique") not in GOALS:
        raise ValueError("Select a supported IMP goal or EXF-0003.02.")
    if goal.get("technique") == "EXF-0003.02":
        asset = next((row for row in payload.system.get("assets", [])
                      if row["id"] == goal.get("target") and row["kind"] == "satellite"), None)
        flow = next((row for row in payload.system.get("flows", [])
                     if row["id"] == goal.get("flow") and row["kind"] == "downlink"), None)
        unit = next((row for row in payload.system.get("units", [])
                     if flow and row["id"] == flow["from"]), None)
        if not asset or not flow or not unit or unit["asset"] != asset["id"] or \
                goal.get("data_kind") not in flow.get("carries", []):
            raise ValueError("For an EXF goal, select the target satellite and the data type on its downlink.")
    if len(payload.system.get("units",[]))>500 or len(payload.system.get("flows",[]))>1200:
        raise ValueError("The project exceeds the analysis limit for elements or flows.")
    calculations, notes = mission_contacts(payload, folder)
    if payload.settings.get("link_mode", "on") == "on" and payload.settings.get("attacker_rf_targets"):
        notes.append("Target flows for attacker equipment were saved as assumptions. RF contact for each device was not calculated.")
    facts = generate_static(payload.system, payload.settings, calculations)
    goal = payload.settings["goal"]
    static = facts.prolog(goal)
    return static, facts, notes, ground_contact_report(payload, calculations)


@lru_cache(maxsize=1)
def technique_names():
    # ID and name of each SatVAL v2 technique from the bundled SPARTA v4.0 STIX snapshot.
    return json.loads(Path(__file__).with_name("sparta_technique_names.json").read_text(encoding="utf8"))


def read_graph(folder, goal, facts):
    def rows(name):
        with (folder/name).open(encoding="utf8",newline="") as stream:
            return list(csv.reader(stream))
    root_term = goal_term(goal)
    leaves = {r["fact"].rstrip("."):r for r in facts.evidence()}
    flow_ends = {args[0]: list(args[1:]) for predicate, args in facts.facts if predicate == "flow"}
    nodes = {}
    radio_leaves = set()
    root_id = None
    for identifier, label, kind, *_ in rows("VERTICES.CSV"):
        node_id = int(identifier)
        if kind not in {"AND","OR","LEAF"} or node_id in nodes:
            raise RuntimeError("The MulVAL graph has an invalid node format.")
        data = {"id":node_id,"kind":kind}
        if kind != "AND":
            term = parse_term(label)
            if term:
                data["predicate"] = term.predicate
                data["arguments"] = [arg.strip("'") for arg in term.arguments]
                if term.predicate in {"carries", "flowKind", "flowProtection"} and term.arguments[0] in flow_ends:
                    data["flow_ends"] = flow_ends[term.arguments[0]]
        if label.replace(" ","")==root_term:
            root_id=node_id
            data["label"]=goal["technique"]
        elif kind=="LEAF":
            fact = leaves.get(label.replace(" ",""))
            data["label"]=label.partition("(")[0]
            if fact:
                data["sources"]=sorted({s.get("input",s.get("calculation","")) for s in fact["sources"]})
                for source in fact["sources"]:
                    if source.get("calculation") in {"directed_ground_route", "onboard_command_route"}:
                        data["route_nodes"] = source["nodes"]
                        data["route_flows"] = source["flows"]
                        break
                if "settings.entry_points" in data["sources"]:
                    entry = re.fullmatch(r"entryPoint\(([a-z][A-Za-z0-9_]*)\)\.", fact["fact"])
                    if entry:
                        data["entry_id"] = entry.group(1)
                if {"satval_contact", "dfd_only_link"} & set(data["sources"]):
                    radio_leaves.add(node_id)
                    term = re.fullmatch(r"link\([^,]+,[^,]+,([^,]+),rf_frame\)\.", fact["fact"])
                    if term:
                        data["frame_flow"] = term[1]
        elif kind=="AND":
            match = re.fullmatch(r"RULE\s+(\d+)\s*\((.*)\)\s*", label.strip())
            tech = _sparta_id_from_rule_label(label)
            data["label"] = match[2].strip() if match else label
            if match:
                data["rule_number"] = int(match[1])
            if tech:
                data["sparta_id"] = tech
                data["technique_name"] = technique_names().get(tech)
        else:
            data["label"]=label.partition("(")[0]
        nodes[node_id]=data
    if root_id is None:
        raise RuntimeError("The selected goal was not found in the MulVAL output.")
    edges=[]
    for conclusion, premise, *_ in rows("ARCS.CSV"):
        a,b=int(conclusion),int(premise)
        if a not in nodes or b not in nodes:
            raise RuntimeError("The MulVAL graph has invalid edges.")
        edges.append({"from":a,"to":b})
    return {"reachable":True,"goal_id":root_id,"nodes":list(nodes.values()),"edges":edges,
            "temporal_review":len(radio_leaves)>1}


def evaluate(folder, goal, facts):
    shutil.copyfile(RULES,folder/"rules.P")
    name="satval-v2-"+uuid4().hex
    args=["docker","run","--rm","--pull=never","--network","none","--name",name,
          "--mount",f"type=bind,source={folder.resolve()},target=/work","-w","/work",
          IMAGE,"bash","-lc","timeout 90 graph_gen.sh /work/static.P -l -r /work/rules.P"]
    try:
        proc=subprocess.run(args,capture_output=True,text=True,encoding="utf8",errors="replace",timeout=110)
    except FileNotFoundError as exc:
        raise HTTPException(503,"Docker executable not found.") from exc
    except subprocess.TimeoutExpired as exc:
        subprocess.run(["docker","rm","-f",name],capture_output=True,timeout=12)
        raise HTTPException(504,"MulVAL calculation timed out.") from exc
    # Docker Desktop can return 1, the same exit code MulVAL uses for an unreachable goal.
    if proc.returncode:
        docker_error = proc.stderr.lower()
        if ("docker" in docker_error and
                ("permission denied" in docker_error or "access is denied" in docker_error)):
            raise HTTPException(503, "Check that the SatVAL server can access the Docker engine.")
        if any(msg in docker_error for msg in ("failed to connect to the docker api",
                                               "cannot connect to the docker daemon",
                                               "error during connect:")):
            raise HTTPException(503, "Cannot connect to the Docker engine. Start Docker Desktop and select Recalculate when the engine is ready.")
    if proc.returncode in (125,126,127):
        raise HTTPException(503,"Check Docker Desktop and the local wilbercui/mulval image.")
    log=folder/"xsb_log.txt"
    log_text=log.read_text(encoding="utf8",errors="replace") if log.is_file() else ""
    if not log_text:
        raise RuntimeError("MulVAL did not produce an XSB log. Check Docker and access to the working directory.")
    if re.search(r"\+\+Error|Undefined predicate|Abort",log_text,re.I):
        raise RuntimeError("XSB could not evaluate the model.")
    if proc.returncode==1 and re.search(r"^No attack paths found\.$",proc.stdout+proc.stderr,re.M) and (folder/"trace_output.P").exists():
        return {"reachable":False,"goal_id":None,"nodes":[],"edges":[]}
    if proc.returncode or not all((folder/f).exists() for f in ("VERTICES.CSV","ARCS.CSV")):
        raise RuntimeError("MulVAL did not return a valid graph.")
    return read_graph(folder,goal,facts)


def process(payload, analyze):
    if not SLOTS.acquire(blocking=False):
        raise HTTPException(429,"Another calculation is running. Try again shortly.")
    try:
        scratch=ROOT/"workspace_data"/"v2_runs"
        scratch.mkdir(parents=True,exist_ok=True)
        with TemporaryDirectory(dir=scratch) as temp:
            folder=Path(temp)
            static,facts,notes,contacts=inputs(payload,folder)
            (folder/"static.P").write_bytes(static.encode("utf8"))
            result={"static":static,"sha256":hashlib.sha256(static.encode("utf8")).hexdigest(),
                    "fact_count":len(facts.facts),"notes":notes,"goal":payload.settings["goal"],
                    "mission_contacts":contacts}
            if analyze:
                result["graph"]=evaluate(folder,result["goal"],facts)
                if result["goal"]["technique"].startswith("IMP-"):
                    result["priority"] = review_priority(result["graph"], facts, result["goal"]["technique"],
                        next(iter(payload.settings.get("entry_points", [])), None),
                        (payload.orbit or {}).get("time"))
                if result["graph"].get("temporal_review"):
                    notes.append("The logic graph includes multiple RF contacts. Review their temporal order separately.")
            return result
    except (RuntimeError,OSError) as exc:
        raise HTTPException(503,str(exc)) from exc
    finally:
        SLOTS.release()


@router.post("/static")
def build_static(payload: Inputs):
    return process(payload,False)


@router.post("/analyze")
def analyze(payload: Inputs):
    return process(payload,True)


@router.get("/examples/operational-proof/inputs")
def operational_proof_inputs():
    from .operational_proof import example_inputs
    return example_inputs()


@router.post("/examples/operational-proof")
def operational_proof():
    from .operational_proof import compare
    if not SLOTS.acquire(blocking=False):
        raise HTTPException(429, "A calculation is running. Try again shortly.")
    try:
        scratch = ROOT / "workspace_data" / "v2_runs"
        scratch.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=scratch) as temp:
            return compare(Path(temp))
    except (RuntimeError, OSError) as exc:
        raise HTTPException(503, str(exc)) from exc
    finally:
        SLOTS.release()
