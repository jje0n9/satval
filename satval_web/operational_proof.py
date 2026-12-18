"""Paired evaluations of one existing design-review fixture, with simulated mission contacts."""
import hashlib
import json

from sparta_rules.static_generator import Facts
from sparta_rules.verify_generated_static_v2 import CASES, model_from_case
from .v2 import Inputs, ROOT, evaluate, inputs
from .priority import review_priority


def example_inputs():
    orbit = json.loads((ROOT / "tests/fixtures/legacy/sparta_static_demo/operational-proof-orbit.json").read_text(encoding="utf8"))
    case = next(c for c in CASES if c["id"] == "configuration_impact")
    system, settings, _ = model_from_case(case)
    uplink, = (f for f in system["flows"] if f["kind"] == "uplink")
    ground, sat = uplink["from"], uplink["to"]
    system["flows"].append({"from": sat, "to": ground, "id": "proof_downlink",
                            "kind": "downlink", "carries": ["telemetry"], "medium": "rf"})
    settings["initial_modes"] = {"s1": "operational"}
    settings["goal"] = {"target": "s1", "technique": "IMP-0009"}
    settings["station_operations"] = [{"station": "gs1", "satellite": "s1",
                                       "start_utc": orbit["time"]["start_utc"],
                                       "end_utc": orbit["time"]["end_utc"]}]
    return Inputs(system=system, settings=settings, orbit=orbit)


def compare(folder):
    payload = example_inputs()
    settings, orbit = payload.settings, payload.orbit
    goal = settings["goal"]
    uplink, = (f for f in payload.system["flows"] if f["kind"] == "uplink")
    ground, sat = uplink["from"], uplink["to"]
    _, baseline, _, contacts = inputs(payload, folder)
    entry, = settings["entry_points"]
    entry_key = ("entryPoint", (entry,))
    frame_key = ("link", (ground, sat, uplink["id"], "rf_frame"))
    if not {entry_key, frame_key} <= baseline.facts.keys():
        raise RuntimeError("Start facts or uplink frame contact were not found in the calculated inputs.")

    runs = []
    graph = None
    for name, excluded in (("baseline", None), ("without_frame", frame_key), ("without_entry", entry_key)):
        work = folder / name
        work.mkdir()
        facts = Facts({k: v for k, v in baseline.facts.items() if k != excluded})
        data = facts.prolog(goal).encode("utf8")
        (work / "static.P").write_bytes(data)
        result = evaluate(work, goal, facts)
        runs.append({"case": name, "reachable": result["reachable"], "facts": len(facts.facts),
                     "sha256": hashlib.sha256(data).hexdigest()})
        if name == "baseline":
            graph = result

    return {"entry": entry, "frame_flow": uplink["id"], "goal": goal, "time": orbit["time"],
            "contacts": contacts, "runs": runs, "graph": graph,
            "priority": review_priority(graph, baseline, goal["technique"], entry, orbit["time"])}
