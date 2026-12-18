import hashlib
import json
import sys

import pytest

from sparta_updater import main
from sparta_updater.evidence import request_data, review_cards, rule_inventory
from sparta_updater.parser import RulesParser
from sparta_updater.scraper import SpartaScraper
from sparta_updater.source_history import History, Source, sentences, technique_url


TID = "REC-0001.01"
RULE = """% V2-0001 REC-0001.01 Example
interaction_rule((observed(A) :- sample(A), sample(B), A \\\\= B),
    rule_desc('REC 0001 01 Example', 1)).
""".replace("\\\\=", "\\=")


def page(body, release="v1", retired=False):
    return Source(TID, "Example", body, release, technique_url(TID), "stix", retired=retired)


def proposal(slot="source.1", role="premise", quote="Two samples"):
    return {"slot": slot, "role": role, "basis": "source", "grade": "H", "case": "A",
            "modality": "stated", "reason": "The number is explicit.", "scope": "Number of samples",
            "claim": quote, "evidence": [{"from": "current", "id": "S1", "quote": quote}]}


def test_diff_history_and_application_are_independent(tmp_path):
    h = History(tmp_path, tmp_path / "one.P")

    def scan(pages, announcements=None):
        return h.observe([TID], pages, "v1", announcements or {}, {TID: ["V2-0001"]}, "hash")

    old = page("Two samples appear. A report may follow.")
    first = scan({TID: old})
    item = first["techniques"][TID]
    assert item["status"] == "first_observation"
    assert item["last_rule_application"] is None
    data = request_data(item, {}, {})
    cards = [proposal(), proposal("source.2", "conclusion", "Two samples")]
    item["evidence_review"] = review_cards(data, {"cards": cards})
    h.record_citations(first)
    assert scan({TID: old})["techniques"][TID]["status"] == "unchanged"
    missing = scan({}, {TID: "retired"})["techniques"][TID]
    assert (missing["status"], missing["disposition"], missing["current"]) == ("unavailable", "review_retirement", None)
    new = page("Three samples appear. A report may follow.", "v2")
    second = scan({TID: new})
    item = second["techniques"][TID]
    assert item["previous"]["snapshot"] == old.snapshot()["snapshot"]
    assert item["changes"] == [{"operation": "replace", "before": ["S1"], "after": ["S1"]}]
    assert {c["slot"] for c in item["affected_draft_cards"]} == {"source.1", "source.2"}
    h.record_applications(second, {TID: ["V2-0099"]}, "changed")
    final = scan({TID: page(new.description, retired=True)})["techniques"][TID]
    assert final["status"] == "retired"
    assert final["last_rule_application"]["rule_ids"] == ["V2-0099"]
    other = History(tmp_path, tmp_path / "two.P").observe([TID], {TID: new}, "v2", {}, {}, "hash")
    assert other["techniques"][TID]["previous"] is None


def test_sentences_and_web_subtechniques(tmp_path):
    text = "A test (e.g. case 1) uses v3.2 and REC-0001.01. A conclusion may follow."
    assert list(sentences(text).values()) == [text.split(". A conclusion")[0] + ".", "A conclusion may follow."]
    scraper = SpartaScraper(cache_dir=tmp_path)
    urls = []

    def fetch(url, key):
        urls.append(url)
        return '<h1>Sample</h1><div class="description-body"><p>Read <a>x</a>.</p><p>Next.</p></div>'

    scraper._fetch_with_cache = fetch
    assert scraper.fetch_technique_detail(TID).description == "Read x.\nNext."
    assert urls == ["https://sparta.aerospace.org/technique/REC-0001/01/"]


def test_occurrences_and_rejected_citations():
    inventory = rule_inventory(RulesParser().parse_text(RULE))
    slots = inventory[TID]["V2-0001"]
    assert [s["term"] for s in slots.values()] == ["observed(A)", "sample(A)", "sample(B)", r"A \= B"]
    source = page("Two samples appear.").snapshot()
    data = request_data({"current": source, "previous": source, "changes": []}, inventory[TID], {})
    cards = [proposal(key, entry["role"]) for key, entry in slots.items()]
    group = {"operator": "AND", "members": ["V2-0001.P1", "V2-0001.P2"], "reason": "Two are stated.",
             "sentence": "S1", "quote": "Two samples"}
    assert review_cards(data, {"cards": cards, "groups": [group]})["groups"][0]["snapshot"] == source["snapshot"]
    cards[1]["evidence"][0]["from"] = "previous"
    cards[2]["evidence"][0]["quote"] = "one sample"
    cards.pop()
    result = review_cards(data, {"cards": cards, "groups": [group]})
    assert result["status"] == "incomplete" and not result["groups"]
    assert [c["grade"] for c in result["cards"]].count(None) == 3
    assert {c["slot"] for c in result["cards"]} == set(slots)
    assert any("requires evidence from current" in err for err in result["errors"])


def bundle(path, version, body):
    objects = [{"type": "x-sparta-collection", "x_sparta_version": version},
               {"type": "attack-pattern", "name": "Sample", "description": body,
                "external_references": [{"source_name": "sparta", "external_id": TID}]}]
    path.write_text(json.dumps({"objects": objects}), encoding="utf-8")


def test_review_cli_offline_and_model_failure(tmp_path, monkeypatch):
    rules = tmp_path / "model.P"
    rules.write_text("% Empty holdout", encoding="utf-8")
    source, previous = tmp_path / "new.json", tmp_path / "old.json"
    bundle(source, "v2", "Two samples appear. The description is available.")
    bundle(previous, "v1", "One sample appears.")
    out = tmp_path / "review"
    args = ["updater", "--rules", str(rules), "--source-bundle", str(source), "--previous-bundle",
            str(previous), "--review-dir", str(out), "--technique", TID]
    monkeypatch.setattr(main, "RuleGenerator", lambda *a, **kw: pytest.fail("Never generate rules in review mode"))
    monkeypatch.setattr(main, "SpartaScraper", lambda **kw: pytest.fail("Unexpected HTTP"))
    monkeypatch.setattr(sys, "argv", args + ["--diff-only"])
    main.main()
    paths = set(out.glob("*.json"))
    diff = json.loads(next(iter(paths)).read_text(encoding="utf-8"))
    assert diff["techniques"][TID]["status"] == "modified"
    assert diff["rules_sha256"] == hashlib.sha256(rules.read_bytes()).hexdigest()
    assert not list(tmp_path.glob("*sparta_version*"))

    class TestBackend:
        reply = json.dumps({"cards": [proposal(), proposal("source.2", "conclusion")]})

        def name(self):
            return "test"

        def generate(self, system, user):
            assert "individual claims" in system and json.loads(user)["previous"]["release"] == "v1"
            return self.reply

    backend = TestBackend()
    monkeypatch.setattr(main, "_backend", lambda args: backend)
    monkeypatch.setattr(sys, "argv", args + ["--source-review"])
    main.main()
    draft_path, = set(out.glob("*.json")) - paths
    draft = json.loads(draft_path.read_text(encoding="utf-8"))
    assert draft["stage"] == "evidence_review"
    evidence = draft["techniques"][TID]["evidence_review"]
    assert evidence["author"] == "test" and evidence["status"] == "draft"
    backend.reply = "invalid json"
    with pytest.raises(SystemExit) as exc:
        main.main()
    assert exc.value.code == 2
    assert rules.read_text(encoding="utf-8") == "% Empty holdout"
    assert len(list(out.glob("*.json"))) == 3


def test_source_only_empty_and_duplicate_claims_fail_closed():
    source = page("Two samples appear.").snapshot()
    data = request_data({"current": source, "previous": None, "changes": []}, {}, {})
    one = proposal()
    result = review_cards(data, {"cards": [one, one]})
    assert result["status"] == "incomplete"
    assert {c["role"] for c in result["cards"]} == {"premise", "conclusion"}
    assert all(c["grade"] is None for c in result["cards"])


def test_review_from_saved_diff_preserves_source_pair(tmp_path, monkeypatch):
    rules = tmp_path / "holdout.P"
    rules.write_text("% held out", encoding="utf-8")
    old = tmp_path / "old.json"
    new = tmp_path / "new.json"
    bundle(old, "v1", "One sample appears.")
    bundle(new, "v2", "Two samples appear.")
    out = tmp_path / "reports"
    base = ["updater", "--rules", str(rules), "--review-dir", str(out)]
    monkeypatch.setattr(sys, "argv", base + ["--diff-only", "--source-bundle", str(new), "--previous-bundle", str(old)])
    main.main()
    diff_path, = out.glob("*.json")
    diff = json.loads(diff_path.read_text(encoding="utf-8"))
    target = diff["techniques"][TID]
    proposed = {"cards": [proposal(), proposal("source.2", "conclusion")],
                "snapshot": target["current"]["snapshot"]}
    inp = tmp_path / "cards.json"
    inp.write_text(json.dumps({"rules_sha256": diff["rules_sha256"], "techniques": {TID: proposed}}), encoding="utf-8")
    monkeypatch.setattr(main, "_backend", lambda args: pytest.fail("Unexpected model"))
    monkeypatch.setattr(main, "SpartaScraper", lambda **kw: pytest.fail("Unexpected HTTP"))
    args = base + ["--source-review", "--from-diff", str(diff_path), "--evidence-input", str(inp)]
    monkeypatch.setattr(sys, "argv", args)
    main.main()
    reviewed_path, = set(out.glob("*.json")) - {diff_path}
    reviewed = json.loads(reviewed_path.read_text(encoding="utf-8"))
    assert reviewed["source_run"] == diff["run"]
    assert reviewed["techniques"][TID]["changes"] == target["changes"]
    assert reviewed["techniques"][TID]["previous"] == target["previous"]
    assert reviewed["techniques"][TID]["evidence_review"]["author"] == "imported"
    rules.write_text("% different", encoding="utf-8")
    with pytest.raises(SystemExit):
        main.main()


def test_live_diff_reads_each_sub_source_and_does_not_acknowledge_release(tmp_path, monkeypatch):
    from sparta_updater.models import SubTechnique, Tactic, Technique

    class LocalPages:
        def __init__(self, **kwargs):
            pass

        def fetch_updates(self):
            return [{"id": TID, "change_type": "modified"}]

        def get_current_version(self):
            return "1.0"

        def fetch_technique_index(self):
            return [{"id": "REC-0001"}]

        def fetch_all_techniques(self, technique_ids, index_data):
            if technique_ids == ["REC-0001"]:
                return [Technique("REC-0001", "Parent", Tactic.REC, "Parent text.",
                                  [SubTechnique(TID, "Child", "")])]
            return [Technique(TID, "Child", Tactic.REC, "Child text.")]

    source = tmp_path / "rules.P"
    source.write_text(RULE, encoding="utf-8")
    out = tmp_path / "reports"
    monkeypatch.setattr(main, "SpartaScraper", LocalPages)
    monkeypatch.setattr(sys, "argv", ["updater", "--rules", str(source), "--diff-only", "--review-dir", str(out)])
    main.main()
    report = json.loads(next(out.glob("*.json")).read_text(encoding="utf-8"))
    child = report["techniques"][TID]
    assert child["associated_rule_ids"] == ["V2-0001"]
    assert child["current"]["description"] == "Child text."
    assert child["current"]["url"].endswith("/REC-0001/01/")
    assert child["last_rule_application"] is None
    assert not list(tmp_path.glob("*sparta_version*"))
