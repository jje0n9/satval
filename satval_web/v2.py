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
                raise ValueError(f"지원하지 않는 링크 매체입니다: {flow['id']}")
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
                raise ValueError("OFF 공격자 접촉 가정은 RF 수신기와 DFD 상향·하향링크 또는 RF 송신기와 상향링크를 선택해야 합니다.")
            if flow.get("medium", "rf") != "rf":
                raise ValueError("OFF 공격자 RF 접촉 가정은 RF 흐름에만 적용됩니다.")
            attacker_links.append({"flow": fid, "resource": resource, "capability": "rf_frame",
                                   "evidence": {"calculation": "attacker_off_assumption", "flow": fid, "resource": resource}})
        return {"links": links, "attacker_links": attacker_links}, [
            f"OFF · DFD의 RF·광 흐름 {len(links)}개를 접촉 계산 없이 임무 링크로 사용했습니다.",
            f"공격자 프레임 접촉 {len(attacker_links)}개는 공격자 가정 탭의 명시적 가정이며 계산 결과가 아닙니다."]
    orbit = payload.orbit
    if not orbit:
        return {}, ([f"궤도 프로필 미입력 · RF/ISL 흐름 {len(radio)}개 미계산"] if radio else [])
    if "include" in orbit or any(not isinstance(s, dict) for s in orbit.get("additional_ground_stations", [])):
        raise ValueError("시나리오는 인라인 장비 설정만 지원합니다.")
    time = orbit["time"]
    a, b = (datetime.fromisoformat(time[k].replace("Z","+00:00")) for k in ("start_utc","end_utc"))
    step = time["step_seconds"]
    if not a.tzinfo or not b.tzinfo or b <= a or isinstance(step,bool) or not isinstance(step,int) or step < 1:
        raise ValueError("UTC 분석 구간과 양의 정수 샘플 간격이 필요합니다.")
    if (b-a).total_seconds()/step * max(1,len(radio)) > 100000:
        raise ValueError("분석 구간을 줄이거나 샘플 간격을 늘려 주세요.")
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
        raise ValueError("지원하지 않는 시나리오 입력입니다.")
    if payload.settings.get("link_mode", "on") not in {"on", "off"}:
        raise ValueError("링크 판정 모드는 ON 또는 OFF여야 합니다.")
    if payload.settings.get("link_mode") == "off" and any(
        not isinstance(row.get("basis"), str) or not row["basis"].strip()
        for row in payload.settings.get("events", [])
    ):
        raise ValueError("OFF 사건 가정에는 확인 가능한 원문 근거가 필요합니다.")
    goal = payload.settings.get("goal", {})
    if goal.get("technique") not in GOALS:
        raise ValueError("지원하는 IMP 목표 또는 EXF-0003.02를 선택하세요.")
    if goal.get("technique") == "EXF-0003.02":
        asset = next((row for row in payload.system.get("assets", [])
                      if row["id"] == goal.get("target") and row["kind"] == "satellite"), None)
        flow = next((row for row in payload.system.get("flows", [])
                     if row["id"] == goal.get("flow") and row["kind"] == "downlink"), None)
        unit = next((row for row in payload.system.get("units", [])
                     if flow and row["id"] == flow["from"]), None)
        if not asset or not flow or not unit or unit["asset"] != asset["id"] or \
                goal.get("data_kind") not in flow.get("carries", []):
            raise ValueError("EXF 목표에는 대상 위성과 그 위성이 보내는 하향 흐름의 데이터 종류를 선택하세요.")
    if len(payload.system.get("units",[]))>500 or len(payload.system.get("flows",[]))>1200:
        raise ValueError("프로젝트의 요소 또는 흐름 수가 분석 한도를 초과했습니다.")
    calculations, notes = mission_contacts(payload, folder)
    if payload.settings.get("link_mode", "on") == "on" and payload.settings.get("attacker_rf_targets"):
        notes.append("공격자 장비의 대상 흐름은 가정으로 저장했습니다. 개별 장비의 RF 접촉은 미계산입니다.")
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
            raise RuntimeError("MulVAL 그래프의 노드 형식이 올바르지 않습니다.")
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
        raise RuntimeError("MulVAL 출력에서 선택한 목표를 찾지 못했습니다.")
    edges=[]
    for conclusion, premise, *_ in rows("ARCS.CSV"):
        a,b=int(conclusion),int(premise)
        if a not in nodes or b not in nodes:
            raise RuntimeError("MulVAL 그래프 연결이 올바르지 않습니다.")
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
        raise HTTPException(503,"Docker 실행 파일을 찾을 수 없습니다.") from exc
    except subprocess.TimeoutExpired as exc:
        subprocess.run(["docker","rm","-f",name],capture_output=True,timeout=12)
        raise HTTPException(504,"MulVAL 계산 시간이 초과되었습니다.") from exc
    # Docker Desktop can return 1, the same exit code MulVAL uses for an unreachable goal.
    if proc.returncode:
        docker_error = proc.stderr.lower()
        if ("docker" in docker_error and
                ("permission denied" in docker_error or "access is denied" in docker_error)):
            raise HTTPException(503, "SatVAL 서버에 Docker 엔진 접근 권한이 있는지 확인하세요.")
        if any(msg in docker_error for msg in ("failed to connect to the docker api",
                                               "cannot connect to the docker daemon",
                                               "error during connect:")):
            raise HTTPException(503, "Docker 엔진에 연결할 수 없습니다. Docker Desktop을 시작하고 엔진이 준비되면 ‘다시 계산’을 누르세요.")
    if proc.returncode in (125,126,127):
        raise HTTPException(503,"Docker Desktop과 로컬 wilbercui/mulval 이미지 상태를 확인하세요.")
    log=folder/"xsb_log.txt"
    log_text=log.read_text(encoding="utf8",errors="replace") if log.is_file() else ""
    if not log_text:
        raise RuntimeError("MulVAL의 XSB 실행 로그가 생성되지 않았습니다. Docker 실행 상태와 작업 폴더 접근 권한을 확인하세요.")
    if re.search(r"\+\+Error|Undefined predicate|Abort",log_text,re.I):
        raise RuntimeError("XSB가 모델을 평가하지 못했습니다.")
    if proc.returncode==1 and re.search(r"^No attack paths found\.$",proc.stdout+proc.stderr,re.M) and (folder/"trace_output.P").exists():
        return {"reachable":False,"goal_id":None,"nodes":[],"edges":[]}
    if proc.returncode or not all((folder/f).exists() for f in ("VERTICES.CSV","ARCS.CSV")):
        raise RuntimeError("MulVAL이 정상적인 그래프를 반환하지 않았습니다.")
    return read_graph(folder,goal,facts)


def process(payload, analyze):
    if not SLOTS.acquire(blocking=False):
        raise HTTPException(429,"다른 계산이 진행 중입니다. 잠시 후 다시 실행하세요.")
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
                    notes.append("여러 RF 접촉을 포함한 논리 그래프입니다. 접촉 간 선후관계는 별도 검토가 필요합니다.")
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
        raise HTTPException(429, "계산이 진행 중입니다. 잠시 후 다시 시도하세요.")
    try:
        scratch = ROOT / "workspace_data" / "v2_runs"
        scratch.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=scratch) as temp:
            return compare(Path(temp))
    except (RuntimeError, OSError) as exc:
        raise HTTPException(503, str(exc)) from exc
    finally:
        SLOTS.release()
