import pytest
from fastapi.testclient import TestClient

from satval_project import Project
from satval_project.exchange import extract_metadata
from satval_web.app import create_app, import_files
from satval_web.editor import edit
from satval_web.templates import space_example


def toggle(project, asset, kind, enabled):
    return edit(project, {"type": "public_source", "id": asset, "kind": kind, "enabled": enabled})


def selections(view):
    return {node["id"]: set(node["public_sources"].values()) for node in view["graph"]["nodes"]
            if node["kind"] == "satellite"}


def test_public_source_catalog_and_round_trip_through_web(tmp_path):
    client = TestClient(create_app(tmp_path))
    groups = client.get("/api/bootstrap").json()["public_source_groups"]
    kinds = {kind for group in groups for key in ("items", "advanced") for kind in group.get(key, {})}
    assert len(groups) == 8 and len(kinds) == 24
    project = space_example()
    project.add_fact("satellite(sat_b).")
    project.add_fact("osintAvailable(sat_b).")
    project.add_fact("reconSourceAvailable(sat_b, open_source, firmware).")
    project.add_fact("reconSourceAvailable(sat_main, archive, firmware).")
    project.add_fact("reconSourceAvailable(sat_main, open_source, future_kind).")
    before = project.static_text()
    result = client.post("/api/project/view", json={"project": project.to_dict()}).json()
    assert selections(result) == {"sat_main": {"command", "rf_link"}, "sat_b": {"firmware"}}
    for kind in sorted(kinds):
        project = toggle(project, "sat_main", kind, True)
    assert project.static_text().startswith(before)
    response = client.post("/api/project/edit", json={"project": project.to_dict(), "operation": {
        "type": "public_source", "id": "sat_main", "kind": "firmware", "enabled": False,
    }})
    assert response.status_code == 200
    edited = response.json()
    expected = {"sat_main": kinds - {"firmware"}, "sat_b": {"firmware"}}
    assert selections(edited) == expected
    source, _ = extract_metadata(edited["static_export_text"])
    assert source.startswith(before)
    for kind in kinds:
        line = f"reconSourceAvailable(sat_main, open_source, {kind})."
        assert source.count(line) == (0 if kind == "firmware" else 1)
    # Test both the actual download and a plain Prolog file without editor metadata.
    for text in (edited["static_export_text"], source):
        for with_scenario in (False, True):
            files = [{"name": "static.P", "text": text}]
            if with_scenario:
                files.append({"name": "scenario.yaml", "text": edited["scenario_text"]})
            result = client.post("/api/project/import", json={"files": files})
            assert result.status_code == 200
            reopened = result.json()
            assert selections(reopened) == expected
            assert reopened["static_text"] == source
            assert reopened["project"]["scenario"] == (project.scenario if with_scenario else {})


def test_legacy_duplicates_comments_other_sources_and_implicit_satellite():
    text = """% archive provenance
reconSourceAvailable('sat_a', 'open_source', 'firmware').
reconSourceAvailable(sat_a, open_source, firmware).
reconSourceAvailable(sat_a, supply_chain, firmware).
osintAvailable(sat_a).
satellite(sat_b).
osintAvailable(sat_b).
"""
    upload = import_files([{"name": "static.P", "text": text}])
    assert upload.static_text() == text
    project = toggle(upload, "sat_a", "firmware", True)
    source = project.static_text()
    assert source.startswith("% archive provenance\nreconSourceAvailable('sat_a', 'open_source', 'firmware').")
    assert "reconSourceAvailable(sat_a, open_source, firmware)." not in source
    assert toggle(project, "sat_a", "firmware", True).static_text() == source
    removed = toggle(project, "sat_a", "firmware", False)
    assert "open_source" not in removed.static_text()
    assert "reconSourceAvailable(sat_a, supply_chain, firmware)." in removed.static_text()
    assert "osintAvailable(sat_b)." in removed.static_text()
    assert "% archive provenance" in removed.static_text()


def test_facts_only_file_recovers_satellite_after_host_service():
    text = ("networkServiceInfo(sat_a, telemetry, tcp, 1234, user).\n"
            "reconSourceAvailable(sat_a, open_source, firmware).\n")
    upload = import_files([{"name": "static.P", "text": text}])
    assert upload.graph()["nodes"][0]["kind"] == "satellite"
    assert toggle(upload, "sat_a", "firmware", True).static_text() == text


@pytest.mark.parametrize("asset,kind,enabled", [
    ("gs", "firmware", True), ("absent", "command", True), ("sat", "future_kind", True),
    ("sat", "command", "false"),
])
def test_invalid_public_source_does_not_change_project(asset, kind, enabled):
    model = Project("Example")
    model.add_fact("satellite(sat).")
    model.add_fact("groundStation(gs).")
    before = model.to_dict()
    with pytest.raises(ValueError):
        toggle(model, asset, kind, enabled)
    assert model.to_dict() == before
