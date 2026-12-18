from pathlib import Path

import pytest

from satval_project import import_project
from satval_project.exchange import export_static, extract_metadata
from satval_web.app import import_files
from satval_web.editor import edit


EXAMPLE = Path(__file__).resolve().parents[1] / "tests/fixtures/legacy/storage_inventory/static.P"


def reopen(text):
    return import_files([{"name": "static.P", "text": text}])


def inventory(p):
    return {n["id"]: n for n in p.graph()["nodes"]}


def set_item(p, action, asset, enabled=True, **fields):
    return edit(p, {"type": action, "id": asset, "enabled": enabled, **fields})


@pytest.mark.parametrize("metadata", [False, True])
def test_satellite_scopes_readers_and_host_accounts_roundtrip(metadata):
    p = import_project(EXAMPLE)
    p.add_fact("hostAccount(sat_b, acct_operator).")
    p.add_fact("localFileProtection(gs_main, engineer, write, ops_archive).")
    p = set_item(p, "storage_material", "ops_archive", False, satellite="sat_a", material="command_details")
    p = set_item(p, "storage_material", "ops_archive", satellite="sat_b", material="fsw_dev_environment")
    for _ in range(2):
        p = set_item(p, "storage_reader", "ops_archive", role="auditor")
        p = set_item(p, "host_account", "gs_main", account="acct_auditor")
    p = set_item(p, "storage_reader", "ops_archive", False, role="operator")
    p = set_item(p, "host_account", "gs_main", False, account="acct_operator")
    text = export_static(p)
    restored = reopen(text if metadata else extract_metadata(text)[0])
    assert restored.static_text() == p.static_text()
    graph = inventory(restored)
    assert list(n for n in graph if "storage" in graph[n]) == ["ops_archive"]
    store = graph["ops_archive"]["storage"]
    assert store["materials"] == {"sat_a": ["status_data"], "sat_b": ["mission_conops", "fsw_dev_environment"]}
    assert store["readers"] == ["auditor"]
    assert list(graph["gs_main"]["host_accounts"].values()) == ["acct_auditor"]
    assert list(graph["sat_b"]["host_accounts"].values()) == ["acct_operator"]
    assert p.static_text().count("localFileProtection(gs_main, auditor, read, ops_archive).") == 1
    assert "localFileProtection(gs_main, engineer, write, ops_archive)." in p.static_text()


def test_legacy_same_path_per_host_quoted_id_unknown_kind_and_acl_only():
    text = """groundStation(gs_a).
satellite(sat_a).
dataArtifact(gs_a, '/data/ops.log', sat_a, legacy_kind).
dataArtifact(gs_a, '/data/ops.log', sat_a, status_data).
localFileProtection(gs_a, operator, read, '/data/ops.log').
localFileProtection(dev_host, operator, read, '/data/ops.log').
hostAccount(dev_host, acct_dev).
"""
    p = reopen(text)
    stores = {n["storage"]["host"]: n for n in inventory(p).values() if "storage" in n}
    assert len(stores) == 2
    assert stores["gs_a"]["id"] != stores["dev_host"]["id"]
    p = set_item(p, "storage_material", stores["gs_a"]["id"], False, satellite="sat_a", material="status_data")
    p = set_item(p, "storage_reader", stores["dev_host"]["id"], False, role="operator")
    q = reopen(export_static(p))
    assert q.static_text() == p.static_text()
    graph = inventory(q)
    assert graph[stores["dev_host"]["id"]]["storage"]["readers"] == []
    assert graph[stores["gs_a"]["id"]]["storage"]["materials"]["sat_a"] == ["legacy_kind"]
    assert graph[stores["gs_a"]["id"]]["storage"]["readers"] == ["operator"]
    assert "localFileProtection(gs_a, operator, read, '/data/ops.log')." in q.static_text()
    assert text == reopen(text).static_text()


def test_delete_store_scopes_does_not_remove_same_path_or_accounts_on_other_hosts():
    p = import_project(EXAMPLE)
    p.add_fact("dataArtifact(dev_host, ops_archive, sat_b, status_data).")
    p.add_fact("localFileProtection(dev_host, ops_archive, read, ops_archive).")
    p.add_fact("hostAccount(dev_host, ops_archive).")
    p = edit(p, {"type": "delete_node", "id": "ops_archive"})
    assert "dataArtifact(gs_main" not in p.static_text()
    assert "localFileProtection(gs_main" not in p.static_text()
    assert "dataArtifact(dev_host, ops_archive, sat_b, status_data)." in p.static_text()
    assert "localFileProtection(dev_host, ops_archive, read, ops_archive)." in p.static_text()
    assert "hostAccount(dev_host, ops_archive)." in p.static_text()


def test_move_configured_store_and_detach_preserve_contents_and_permissions():
    p = import_project(EXAMPLE)
    p = edit(p, {"type": "storage_host", "id": "ops_archive", "host": "sat_b"})
    graph = inventory(p)
    assert graph["ops_archive"]["parent_id"] == graph["ops_archive"]["storage"]["host"] == "sat_b"
    assert "dataArtifact(sat_b, ops_archive, sat_a, command_details)." in p.static_text()
    assert "localFileProtection(sat_b, operator, read, ops_archive)." in p.static_text()
    p = edit(p, {"type": "layout", "spatial": True, "positions": {"ops_archive": {"x": 8000, "y": 5000}}})
    node = inventory(reopen(export_static(p)))["ops_archive"]
    assert not node.get("parent_id") and node["storage"]["host"] == "sat_b"
    assert node["dfd_type"] == "data_store"


def test_new_unplaced_store_and_account_do_not_imply_other_facts():
    p = reopen("groundStation(gs).\nsatellite(sat).")
    p = edit(p, {"type": "add_node", "kind": "data_store", "id": "records"})
    p = edit(p, {"type": "storage_host", "id": "records", "host": "gs"})
    p = set_item(p, "storage_material", "records", satellite="sat", material="status_data")
    p = set_item(p, "host_account", "gs", account="acct_operator")
    assert "localFileProtection(" not in p.static_text()
    assert "credentialExposure(" not in p.static_text()
    with pytest.raises(ValueError):
        set_item(p, "storage_material", "records", satellite="unknown", material="status_data")
    with pytest.raises(ValueError):
        set_item(p, "host_account", "records", account="invalid")
    with pytest.raises(ValueError):
        set_item(p, "host_account", "gs", account="Account")
