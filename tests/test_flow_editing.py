from copy import deepcopy

import pytest

from satval_project import Project
from satval_web import dfd
from satval_web.editor import edit, new_project


def model(kind="data_flow"):
    p = new_project()
    for index, asset in enumerate(("a", "b", "c")):
        p = edit(p, {"type": "add_node", "id": asset, "kind": "process", "x": index * 300, "y": 0})
    p = edit(p, {"type": "add_flow", "source": "a", "target": "b", "kind": kind,
                 "label": "명령", "protocol": "tcp", "port": 443})
    return p, p.graph()["flows"][0]["id"]


@pytest.mark.parametrize("kind", ["data_flow", "internal_bus", "network_access"])
def test_route_roundtrip_and_reconnect_preserve_identity_and_payload(kind):
    p, fid = model(kind)
    static, scenario = p.static_text(), deepcopy(p.scenario)
    p = edit(p, {"type": "flow_route", "id": fid, "offset": {"x": 30, "y": -80}})
    assert p.static_text() == static and p.scenario == scenario
    p = Project.from_dict(p.to_dict())
    before = dfd.project_graph(p)["flows"][0]
    assert before["route_offset"] == {"x": 30, "y": -80}
    p = edit(p, {"type": "reconnect_flow", "id": fid, "source": "c", "target": "b",
                 "source_handle": "bottom", "target_handle": "left"})
    after = dfd.project_graph(p)["flows"][0]
    assert after["id"] == fid and after["source"] == "c" and after["target"] == "b"
    assert after["arguments"] == before["arguments"]
    assert after["label"] == before["label"] and after["route_offset"] == before["route_offset"]
    assert after["source_handle"] == "bottom" and after["target_handle"] == "left"
    assert p.scenario == scenario and "linkCapable" not in p.static_text()
    if kind != "data_flow":
        assert next(s for s in p.facts if s.id == fid).fact.arguments[:2] == ["c", "b"]
    p = edit(p, {"type": "flow_route", "id": fid, "offset": None})
    assert "route_offset" not in dfd.project_graph(p)["flows"][0]


@pytest.mark.parametrize("offset", [{"x": float("nan"), "y": 1}, {"x": True, "y": 1}, {"x": None, "y": 1}, {"x": 0}, []])
def test_bad_route_is_rejected_atomically(offset):
    p, fid = model()
    before = p.to_dict()
    with pytest.raises(ValueError):
        edit(p, {"type": "flow_route", "id": fid, "offset": offset})
    assert p.to_dict() == before
    imported = deepcopy(before)
    imported["diagram"]["flow_metadata"][fid]["route_offset"] = offset
    with pytest.raises(ValueError):
        Project.from_dict(imported)


def test_reconnect_unknown_endpoint_is_atomic():
    p, fid = model("network_access")
    before = p.to_dict()
    with pytest.raises(ValueError):
        edit(p, {"type": "reconnect_flow", "id": fid, "source": "missing", "target": "b"})
    assert p.to_dict() == before


def test_property_edit_retains_custom_route_even_when_flow_kind_changes():
    p, fid = model()
    p = edit(p, {"type": "flow_route", "id": fid, "offset": {"x": -10, "y": 150}})
    p = edit(p, {"type": "update_flow", "id": fid, "source": "a", "target": "b", "kind": "network_access",
                 "protocol": "udp", "port": 53, "label": "조회"})
    flow = dfd.project_graph(p)["flows"][0]
    assert flow["route_offset"] == {"x": -10, "y": 150} and flow["label"] == "조회"
    assert flow["arguments"] == ["udp", "53"]


def test_domain_library_groups_and_all_templates_can_be_added():
    catalog = dfd.palette()
    assert {v["group"] for v in catalog.values()} == {"space", "ground", "shared"}
    assert catalog["pnt_payload"]["group"] == "space"
    assert catalog["ground_tracking"]["group"] == "ground"
    assert catalog["file_system"]["group"] == "shared"
    p = new_project()
    for key, item in catalog.items():
        p = edit(p, {"type": "add_node", "kind": key, "id": "test_" + key, "label": item["label"]})
    graph = dfd.project_graph(Project.from_dict(p.to_dict()))
    assert len(graph["nodes"]) == len(catalog)
    assert not graph["flows"]
    assert "vulExists" not in p.static_text()
