from copy import deepcopy
from dataclasses import asdict
import json
from pathlib import Path

import pytest
import yaml

from satval_project import Fact, Project, ProjectValidationError, import_project, load_project
from satval_project.prolog import parse_document, parse_fact, parse_term
from satval_input_generator.scenario import load_scenario
from satval_project.exchange import extract_metadata


ROOT = Path(__file__).resolve().parents[1]
CASES = ["e01_rf_replay_from_scratch", "e02_component_cross_sat_linked"]


def example(case=CASES[0]):
    base = ROOT / "tests" / "fixtures" / "legacy" / case
    return import_project(base / "static.P", base / "scenario.yaml")


@pytest.mark.parametrize("case", CASES)
def test_legacy_project_roundtrip_preserves_static_and_engine_config(tmp_path, case):
    project = example(case)
    assert project.validate() == []
    source = ROOT / "tests" / "fixtures" / "legacy" / case
    assert project.static_text() == (source / "static.P").read_text(encoding="utf-8")
    project.save(tmp_path / "model.satval.json")
    restored = load_project(tmp_path / "model.satval.json")
    assert restored.to_dict() == project.to_dict()
    paths = restored.export_inputs(tmp_path / "export")
    assert extract_metadata(paths["static"].read_text(encoding="utf-8"))[0] == project.static_text()
    assert "include" not in yaml.safe_load(paths["scenario"].read_text(encoding="utf-8"))
    assert asdict(load_scenario(source / "scenario.yaml")) == asdict(load_scenario(paths["scenario"]))
    imported_again = import_project(paths["static"], paths["scenario"])
    assert imported_again.graph() == project.graph()


def test_graph_is_a_projection_not_a_second_mutable_model():
    project = example(CASES[1])
    graph = project.graph()
    assert len(graph["nodes"]) == 8
    assert len(graph["flows"]) == 1
    assert graph["flows"][0]["source"] == "relay_rf_frontend"
    assert graph["flows"][0]["target"] == "relay_isl_router"
    assert graph["flows"][0]["kind"] == "internal_bus"
    # ISL endpoints alone must not be reported as a calculated radio link.
    assert not any(flow["kind"] in {"rf", "isl"} for flow in graph["flows"])
    graph["nodes"][0]["physical"]["id"] = "changed"
    assert project.graph()["nodes"][0]["id"] != "changed"


def test_editing_model_changes_export_and_preserves_other_facts(tmp_path):
    project = example()
    auth = next(s for s in project.facts if s.fact.predicate == "protocolAuthService")
    project.replace_fact(auth.id, "protocolAuthService(ttc_rf_frontend_module, uplink, ccsds_tc, enabled).")
    project.set_entry("ttc_rf_frontend_module")
    project.set_target("ttc_rf_frontend_module", goals=["replayCmd(red_team, ttc_rf_frontend_module)"])
    project.scenario["entities"]["attacker"]["location"]["lat_deg"] = 35.0
    paths = project.export_inputs(tmp_path)
    text = paths["static"].read_text(encoding="utf-8")
    assert "attackerLocated(red_team)" not in text
    assert "attackerLocated(ttc_rf_frontend_module)." in text
    assert "attackGoal(replayCmd(red_team, ttc_rf_frontend_module))." in text
    assert "protocolAuthService(ttc_rf_frontend_module, uplink, ccsds_tc, disabled)" not in text
    assert "protocolAntiReplay(ttc_rf_frontend_module, uplink, ccsds_tc, weak)." in text
    assert load_scenario(paths["scenario"]).att.lat == 35.0


def test_build_a_model_without_legacy_static_input(tmp_path):
    original = example()
    project = Project("new diagram", scenario={key: deepcopy(value) for key, value in original.scenario.items() if key != "entities"})
    for kind, config in [("attacker", original.scenario["entities"]["attacker"]),
                         ("satellite", original.scenario["entities"]["satellite"][0])]:
        project.add_node(config["id"], kind, physical=config)
    project.add_node("receiver", "component", parent_id="sat_main", label="명령 수신부")
    project.add_node("processor", "component", parent_id="sat_main")
    project.add_flow("receiver", "processor", "internal_bus", protocol="ttc_bus")
    project.add_fact("hasRFReceiver(receiver).")
    project.add_fact("rfEndpoint(receiver, uplink).")
    project.set_entry("red_team")
    project.set_target("processor", goals=["modifyOnBoardValues(red_team, processor)"])
    project.diagram["nodes"]["receiver"].update(x=123, y=456)
    project.diagram["boundaries"] = [{"id": "flight", "label": "위성 내부", "members": ["receiver", "processor"]}]
    project.save(tmp_path / "new.satval.json")
    restored = load_project(tmp_path / "new.satval.json")
    assert restored.validate() == []
    restored.export_inputs(tmp_path / "inputs")
    assert "internalBusConnection(receiver, processor, ttc_bus)." in restored.static_text()
    assert restored.diagram == project.diagram
    assert restored.graph()["nodes"][-2]["label"] == "명령 수신부"
    with pytest.raises(ValueError, match="computed"):
        restored.add_flow("red_team", "receiver", "rf")


def test_parser_retains_quotes_comments_decimals_and_unsupported_clauses():
    text = "% header with a period.\ncustom('a,b.%', nested(1.25, 'it''s')). % inline\n/* block. */\n:- table x/1.\nx(A) :- y(A).\nlist_value([a,b]).\n% trailing comment\n"
    statements = parse_document(text)
    assert "".join(s.render() for s in statements) == text
    structured = [s.fact for s in statements if s.fact]
    assert len(structured) == 1
    assert structured[0].arguments == ["'a,b.%'", "nested(1.25, 'it''s')"]
    assert sum(s.opaque for s in statements) == 3
    assert parse_fact("a(thing). :- evil.") is None
    assert parse_fact("a('unterminated).") is None
    assert parse_term("p(a,,b)") is None


def test_unknown_fields_and_statements_are_preserved_and_reported(tmp_path):
    project = example()
    project.statements += parse_document("\ncustomUnknown(sat_main, 'new field').\ncustom_rule(X) :- customUnknown(X, _).\n")
    # Imported fragments have their own IDs; use new IDs when combining documents.
    for i, statement in enumerate(project.statements):
        statement.id = f"s{i}"
    project.scenario["future_setting"] = {"vendor": "custom", "enabled": True}
    project.scenario["entities"]["satellite"][0]["future_sensor"] = {"units": "km"}
    project.save(tmp_path / "unknown.satval.json")
    restored = load_project(tmp_path / "unknown.satval.json")
    codes = {issue.code for issue in restored.validate()}
    assert {"unknown_predicate", "opaque_statement"} <= codes
    paths = restored.export_inputs(tmp_path / "export")
    assert "custom_rule(X) :- customUnknown(X, _)." in paths["static"].read_text(encoding="utf-8")
    scenario = yaml.safe_load(paths["scenario"].read_text(encoding="utf-8"))
    assert scenario["future_setting"] == project.scenario["future_setting"]
    assert scenario["entities"]["satellite"][0]["future_sensor"] == {"units": "km"}


@pytest.mark.parametrize("step", [0, -10, 1.5, True, "not a number", "300.0", "1e2"])
def test_invalid_time_step_cannot_reach_engine(tmp_path, step):
    project = example()
    project.scenario["time"]["step_seconds"] = step
    with pytest.raises(ProjectValidationError, match="positive integer"):
        project.export_inputs(tmp_path)
    assert not (tmp_path / "static.P").exists()


def test_validation_reports_dangling_references_cycles_and_wrong_arities():
    project = example()
    project.add_fact("internalBusConnection(ttc_rf_frontend_module, missing_component, can_bus).")
    project.diagram['flows']=[{'id':'bad','source':'ttc_rf_frontend_module','target':'absent_diagram_node','kind':'data_flow','origin':'design'}]
    project.add_fact("componentOf(sat_main, ttc_rf_frontend_module).")
    project.add_fact("hasRFReceiver(ttc_rf_frontend_module, wrong).")
    project.analysis["target_ids"] = ["unknown"]
    codes = {issue.code for issue in project.validate() if issue.severity == "error"}
    assert {"flow_reference", "containment_cycle", "predicate_arity", "target_reference"} <= codes


def test_schema_unknown_versions_and_duplicate_json_keys_are_rejected(tmp_path):
    data = example().to_dict()
    data["schema_version"] = 2
    with pytest.raises(ValueError, match="schema_version"):
        Project.from_dict(data)
    file = tmp_path / "bad.json"
    file.write_text('{"schema_version":1,"schema_version":2}', encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate JSON key"):
        load_project(file)
    data = example().to_dict()
    data["statements"][0]["fact"]["arguments"] = ["a). evil("]
    with pytest.raises(ValueError, match="Invalid arguments"):
        Project.from_dict(data)


def test_include_collection_and_multi_document_satellites(tmp_path):
    original = example()
    (tmp_path / "static.P").write_text(original.static_text(), encoding="utf-8")
    attacker = original.scenario["entities"]["attacker"]
    satellite = original.scenario["entities"]["satellite"][0]
    (tmp_path / "att.yaml").write_text(yaml.safe_dump(attacker), encoding="utf-8")
    second = deepcopy(satellite)
    second["id"] = "sat_second"
    (tmp_path / "sats.yaml").write_text(yaml.safe_dump_all([{"satellites": [satellite]}, second]), encoding="utf-8")
    scenario = deepcopy(original.scenario)
    scenario.pop("entities")
    scenario["include"] = {"attacker": "att.yaml", "satellites": "sats.yaml"}
    (tmp_path / "scenario.yaml").write_text(yaml.safe_dump(scenario), encoding="utf-8")
    project = import_project(tmp_path / "static.P", tmp_path / "scenario.yaml")
    assert [sat["id"] for sat in project.scenario["entities"]["satellite"]] == ["sat_main", "sat_second"]
    assert set(project.provenance["scenario_sources"]) == {"scenario.yaml", "att.yaml", "sats.yaml"}


def test_duplicate_yaml_keys_are_not_silently_overwritten(tmp_path):
    (tmp_path / "static.P").write_text("attacker(a).", encoding="utf-8")
    (tmp_path / "scenario.yaml").write_text("time: {}\ntime: {}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate YAML key"):
        import_project(tmp_path / "static.P", tmp_path / "scenario.yaml")


def test_exports_do_not_overwrite_existing_inputs_by_default(tmp_path):
    project = example()
    project.export_inputs(tmp_path)
    with pytest.raises(FileExistsError):
        project.export_inputs(tmp_path)


def test_replacing_and_removing_facts_keep_surrounding_comments():
    project = Project("comments", parse_document("% first\na(one).\n% second\nb(two).\n% end\n"))
    project.replace_fact("s000001", "a(changed).")
    project.remove_fact("s000002")
    assert project.static_text() == "% first\na(changed).\n% second\n\n% end\n"


@pytest.mark.parametrize("change,code", [
    (lambda p: p.scenario["time"].update(end_utc="2026-05-13T00:00:00Z"), "time_order"),
    (lambda p: p.scenario["time"].update(start_utc="2026-05-14T00:00:00"), "time_value"),
    (lambda p: p.scenario["entities"]["attacker"]["location"].update(lat_deg=91), "coordinate"),
    (lambda p: p.scenario["entities"]["attacker"]["rf"]["uplink_tx"].update(freq="missing"), "frequency_reference"),
    (lambda p: p.scenario["entities"]["satellite"][0]["orbit"].update(tle={}), "missing_tle"),
    (lambda p: p.analysis.update(target_ids=["red_team"]), "goal_target_mismatch"),
])
def test_invalid_physical_settings_and_target_mismatch(change, code):
    project = example()
    change(project)
    assert code in {issue.code for issue in project.validate() if issue.severity == "error"}


def test_non_ground_protocol_is_not_created_by_dfd_flow_editor():
    project = example(CASES[1])
    with pytest.raises(ValueError, match="lowercase"):
        project.add_flow("relay_rf_frontend", "relay_isl_router", "internal_bus", protocol="Protocol")


def test_draft_can_be_saved_before_physical_configuration_is_complete(tmp_path):
    project = Project("draft")
    project.add_node("sat_draft", "satellite")
    project.save(tmp_path / "draft.satval.json")
    restored = load_project(tmp_path / "draft.satval.json")
    assert restored.graph()["nodes"][0]["id"] == "sat_draft"
    with pytest.raises(ProjectValidationError):
        restored.export_inputs(tmp_path / "inputs")


def test_parent_satellite_can_be_selected_as_target():
    project = example()
    project.analysis["target_ids"] = ["sat_main"]
    assert project.validate() == []


def test_known_capability_assets_are_recovered_and_bad_constraints_are_diagnosed():
    project = example()
    project.add_fact("hasRFReceiver(unmodeled_receiver).")
    project.scenario["isl_constraints"] = "invalid mapping"
    codes = {issue.code for issue in project.validate()}
    assert 'constraints_shape' in codes
    assert 'unmodeled_receiver' in {n['id'] for n in project.graph()['nodes']}


def test_cli_rejects_invalid_project_and_exposes_export_warnings(tmp_path):
    import subprocess
    import sys

    project = example()
    project.add_fact("customFact(sat_main).")
    path = tmp_path / "cli.satval.json"
    project.save(path)
    result = subprocess.run([sys.executable, "-m", "satval_project", "export", str(path),
                             "--out-dir", str(tmp_path / "export")], cwd=ROOT, capture_output=True)
    assert result.returncode == 0, result.stderr
    assert "unknown_predicate" in {i["code"] for i in json.loads(result.stdout)["warnings"]}
    project.scenario["time"]["step_seconds"] = 0
    project.save(path)
    result = subprocess.run([sys.executable, "-m", "satval_project", "validate", str(path)],
                            cwd=ROOT, capture_output=True)
    assert result.returncode == 2
    assert json.loads(result.stdout)["valid"] is False
