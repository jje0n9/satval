import json
import shutil
import sys

import pytest
from openpyxl import load_workbook
from rich.console import Console

from experiments.sparta_v3_0 import blind_v31 as blind
from sparta_updater import config, main
from sparta_updater.chain_map import ChainMapLoader
from sparta_updater.differ import RuleDiffer
from sparta_updater.generator import RuleGenerator
from sparta_updater.models import DiffStatus, GeneratedRule, ReviewAction, ReviewedRule, Tactic, Technique
from sparta_updater.parser import RulesParser
from sparta_updater.predicate_dict import get_all_descriptions
from sparta_updater.reviewer import Reviewer
from sparta_updater.rule_summary import RuleSummaryBuilder


@pytest.mark.parametrize("path,counts", [
    (config.CURRENT_RULES, (565, 543, 109)),
    (blind.BASELINE, (469, 447, 108)),
    (config.LEGACY_RULES, (502, 341, 300)),
])
def test_selected_corpus_matches_its_workbook_and_index(path, counts):
    parsed = RulesParser(path).parse()
    assert (ChainMapLoader(parsed).rule_count(), len(RuleSummaryBuilder(parsed).build_all()),
            len(get_all_descriptions(parsed))) == counts
    index = json.loads(config.index_path_for(path).read_text(encoding="utf-8"))
    assert len(index["rules"]) == counts[0]


def test_blind_context_cannot_fall_back_to_gold(tmp_path, monkeypatch):
    parsed = RulesParser(blind.BASELINE).parse()
    original = RulesParser(config.CURRENT_RULES).parse()
    generator = RuleGenerator(None, parsed, RulesParser(), original_parsed=original)
    for tid, (name, description) in blind.CARDS.items():
        tech = Technique(tid, name, Tactic(tid.split("-")[0]), description)
        text = generator._build_system_prompt() + generator._build_generation_prompt(tech, [])
        assert all(r.rule_desc_text not in text and r.raw_text not in text
                   for r in original.sparta_id_to_rules[tid])
        assert "impact/2" not in text and "canUseRFTransmitter" not in text
        assert not generator.chain_map_loader.get_neighbor_chain(tid)
    wrong = tmp_path / "unrelated.xlsx"
    shutil.copy2(config.chain_path_for(config.CURRENT_RULES), wrong)
    with pytest.raises(ValueError):
        ChainMapLoader(parsed, path=wrong).rule_count()
    for env, function in (("SATVAL_CHAIN_MAP_FILE", config.chain_path_for),
                          ("SATVAL_RULE_INDEX_FILE", config.index_path_for)):
        monkeypatch.setenv(env, str(function(config.CURRENT_RULES)))
        with pytest.raises(ValueError, match="another rules file"):
            function(blind.BASELINE)


def test_apply_and_rebuild_in_an_isolated_copy(tmp_path, monkeypatch):
    path = tmp_path / "fixture.P"
    path.write_text("primitive(input(_item)).\nderived(label(_item)).\n"
                    "% V2-0007 REC-0001 fixture\n"
                    "interaction_rule((label(X) :- input(X)), rule_desc('REC 0001 Label', 1)).\n",
                    encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["updater", "--rules", str(path), "--refresh-context"])
    monkeypatch.setattr(main, "SpartaScraper", lambda **kwargs: pytest.fail("unexpected network path"))
    main.main()
    parsed = RulesParser(path).parse()
    text = ("interaction_rule((label(X) :- input(X), input('10% code')), % extra )\n"
            " rule_desc('REC 0002 Second label', 1)).")
    generated = GeneratedRule("REC-0002", text, [], [], [], Tactic.REC, [], [])
    reviewed = ReviewedRule(generated, ReviewAction.ACCEPT, text, [], [], [])
    reviewer = Reviewer(Console(), path)
    assert reviewer.apply_rules([reviewed], parsed).inserted_count == 1
    with pytest.raises(ValueError, match="changed since review"):
        reviewer.apply_rules([reviewed], parsed)
    main.main()
    parsed = RulesParser(path).parse()
    assert ChainMapLoader(parsed).rule_count() == 2
    assert reviewer.apply_rules([reviewed], parsed).inserted_count == 0
    wb = load_workbook(config.chain_path_for(path), read_only=True)
    try:
        assert wb["Rule_Descriptions"]["B11"].value == "V2-0008"
        assert wb["Rule_Descriptions"]["D11"].value == "REC 0002 Second label"
    finally:
        wb.close()
    rows = json.loads(config.index_path_for(path).read_text(encoding="utf-8"))["rules"]
    assert rows[1] == {"id":"V2-0008", "head":"label/1", "body":["input/1"]}


def test_existing_excluded_technique_is_counted_and_not_scheduled():
    parsed = RulesParser(config.CURRENT_RULES).parse()
    tech = Technique("IA-0005", "Reviewed", Tactic.IA, "")
    report = RuleDiffer(parsed, [tech], updated_ids={tech.id}).diff()
    assert report.covered_techniques[0].status == DiffStatus.COVERED
    assert report.covered_techniques[0].existing_rules
    assert not report.actionable_techniques


def test_refresh_keeps_both_tables_in_an_existing_workbook(tmp_path, monkeypatch):
    source = tmp_path / blind.BASELINE.name
    shutil.copy2(blind.BASELINE, source)
    workbook = config.chain_path_for(source)
    shutil.copy2(config.chain_path_for(blind.BASELINE), workbook)
    monkeypatch.setattr(sys, "argv", ["updater", "--rules", str(source), "--refresh-context"])
    main.main()
    wb = load_workbook(workbook)
    try:
        assert wb["Rule_Descriptions"].tables["RuleDescriptions"].ref == "B9:H478"
        assert wb["Rule_Chain_Map"].tables["RuleChainMap"].ref == "A1:P470"
    finally:
        wb.close()


def test_v2_arity_checks_and_archived_scoring_are_independent():
    from experiments.sparta_v3_0.score_v31 import ArchivedRQ3Validator
    from sparta_updater.predicate_dict import V2_INPUTS

    parser = RulesParser(config.CURRENT_RULES)
    parsed = parser.parse()
    assert set(V2_INPUTS) == {f"{p.name}/{p.arity}" for p in parsed.primitives}
    assert "kind of data" in get_all_descriptions(parsed)["records/3"]
    draft = ("interaction_rule((designKnowledge(X) :- records(X, tag(a,b), 'a,b')), "
             "rule_desc('REC 0001 Test', 1)).")
    generator = RuleGenerator(None, parsed, parser)
    assert not generator._check_predicates(draft)
    wrong = draft.replace("records(X, tag(a,b), 'a,b')", "not(records(X, 'a,b'))")
    assert "records/2" in " ".join(generator._check_predicates(wrong))
    assert not ArchivedRQ3Validator(None, parsed, parser)._check_predicates(wrong)
    assert "not declared as derived" in " ".join(generator._check_predicates(
        draft.replace("designKnowledge(X)", "records(X,Y,Z)")))
    assert generator._check_predicates("% NEW_TABLED: records/3\n" + draft)


def test_apply_rechecks_v2_edits_and_keeps_declared_overloads(tmp_path):
    path = tmp_path / "rules.P"
    path.write_text("primitive(input(_a)).\nderived(label(_a)).\n:- table label/1.\n"
                    "% V2-0001 REC-0001 Fixture\n"
                    "interaction_rule((label(X) :- input(X)), rule_desc('REC 0001 Fixture', 1)).\n",
                    encoding="utf-8")
    parser = RulesParser(path)
    initial = path.read_bytes()
    result = "interaction_rule((label(X,Y) :- input(X,Y)), rule_desc('REC 0002 Pair', 1))."
    generated = GeneratedRule("REC-0002", result, [], [], [], Tactic.REC, [], [])
    edited = ReviewedRule(generated, ReviewAction.EDIT, result, [], ["label/2"], ["label/2"])
    reviewer = Reviewer(Console(), path)
    with pytest.raises(ValueError, match="input/2"):
        reviewer.apply_rules([edited], parser.parse())
    assert path.read_bytes() == initial
    assert not list(tmp_path.glob("*_backup_*"))
    edited.final_primitives = ["primitive(input(_a, _b))."]
    added = reviewer.apply_rules([edited], parser.parse())
    assert added.inserted_count == 1
    parsed = parser.parse()
    assert {p.arity for p in parsed.primitives if p.name == "input"} == {1, 2}
    assert {p.arity for p in parsed.derived if p.name == "label"} == {1, 2}
    assert set(parsed.tabled) == {("label", 1), ("label", 2)}
    assert reviewer.apply_rules([edited], parsed).inserted_count == 0


def test_context_detects_index_content_drift_with_valid_hash_and_count(tmp_path, monkeypatch):
    source = tmp_path / blind.BASELINE.name
    shutil.copy2(blind.BASELINE, source)
    index_path = config.index_path_for(source)
    index = json.loads(config.index_path_for(blind.BASELINE).read_text(encoding="utf-8-sig"))
    index["rules"][0]["body"] = ["incorrect/1"]
    index_path.write_text(json.dumps(index), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["updater", "--rules", str(source), "--check-context"])
    with pytest.raises(ValueError, match="Rule index does not match"):
        main.main()
