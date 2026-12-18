import csv
import json
import sqlite3
import sys
from collections import Counter
from contextlib import closing
from pathlib import Path

import pytest

from experiments.sparta_v3_0 import blind_v31 as blind, run_v31 as run, score_v31 as score
from experiments.sparta_v3_0 import local_routes as local
from experiments.sparta_v3_0 import context_v31 as context
from experiments.sparta_v3_0.workflow_v31 import Workflow


def test_blind_collection_resume_and_scoring(tmp_path, monkeypatch):
    seen = []
    for name in run.KEYS.values():
        monkeypatch.setenv(name, "fixture-key")

    def post(url, *, json, headers, **kwargs):
        claude = "anthropic" in url
        provider = "claude" if claude else "gpt"
        assert "tools" not in json and kwargs["allow_redirects"] is False
        assert headers["x-api-key" if claude else "Authorization"].endswith("fixture-key")
        chat = json["messages"]
        assert len(chat) == (1 if claude else 2)
        assert (json["system"] if claude else chat[0]["content"]) == blind.SYSTEM
        prompt = chat[-1]["content"]
        tid = next(t for t in blind.CARDS if t in prompt)
        seen.append((provider, tid, prompt))
        # Use an unrelated symbolic review fixture. Only the plumbing is tested.
        sample = ("interaction_rule((designKnowledge(S) :- publiclyAvailable(S, design_config)), "
                  f"rule_desc('{tid.replace('-', ' ')} Review', 1)).")
        if len(seen) == 1:
            sample = "unparseable"
        data = dict(id="fixture", model=run.MODELS[provider], usage={})
        if claude:
            data.update(content=[dict(type="text", text=sample)], stop_reason="end_turn")
        else:
            data.update(choices=[dict(message=dict(content=sample), finish_reason="stop")])

        class Response:
            status_code = 200
            headers = {}

            def json(self):
                return data
        return Response()

    monkeypatch.setattr(run.requests, "post", post)
    with closing(sqlite3.connect(tmp_path / "trial.sqlite3")) as db:
        with monkeypatch.context() as guard:
            read_original = Path.read_bytes
            def allow_baseline_only(path):
                assert path == blind.BASELINE
                return read_original(path)
            guard.setattr(Path, "read_bytes", allow_baseline_only)
            guard.setattr(Path, "read_text", lambda *args, **kwargs: pytest.fail("unexpected context file"))
            baseline, prompts = blind.blind_inputs()
            plan = run.protocol(prompts)
            run.prepare(db, tmp_path, plan)
            run.collect(db, ["claude"], prompts)
            run.collect(db, list(run.MODELS), prompts)
            run.collect(db, list(run.MODELS), prompts)
        assert Counter((p,t) for p,t,_ in seen) == {(p,t):5 for p in run.MODELS for t in blind.CARDS}
        assert all(s == prompts[t] for _,t,s in seen)
        full = score.RulesParser().parse_file(score.REFERENCE)
        for tid in blind.CARDS:
            assert all(r.raw_text not in prompts[tid] for r in full.sparta_id_to_rules[tid])
        run.export_scores(db, tmp_path, baseline)
        with (tmp_path / "comparison.csv").open(encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        assert len(rows) == 6
        claude = next(r for r in rows if r["provider"] == "claude" and r["technique"] == "IA-0013")
        assert claude["syntax_valid"] == "4/5"
        assert float(claude["output_stability"]) == 0.6
        assert len((tmp_path / "generations.jsonl").read_text(encoding="utf-8").splitlines()) == 20
        assert "fixture-key" not in json.dumps(list(db.iterdump()))
        with pytest.raises(ValueError, match="different protocol"):
            run.prepare(db, tmp_path, {**plan, "temperature": 0.7})


def test_paper_predicate_sets_and_empty_pairs():
    text = "interaction_rule((label(X) :- entry(X), entry(Y), role(X,R)), rule_desc('X', 1))."
    recall, connect, sig = score.trial_metrics(text, {"role", "other"}, {"label"})
    assert (recall, connect) == (0.5, 1.0)
    assert score.stability([sig, sig, set(), set(), set()]) == 0.4
    assert score.trial_metrics("", set(), set()) == (1.0, 0.0, set())


@pytest.mark.parametrize("fenced", [False, True])
def test_comment_positions_do_not_change_the_parsed_rules_or_rq3(fenced):
    parsed, _ = blind.blind_inputs()
    parser = score.RulesParser()
    validator = score.RuleGenerator(None, parsed, parser)
    technique = score.Technique("IA-0013", "Review", score.Tactic("IA"), "")
    first = """interaction_rule(
      (designKnowledge(X) :- publiclyAvailable(X, '50% /* fake(x) */')),
      rule_desc('IA 0013 Review', 1))."""
    second = "interaction_rule((label(X) :- designKnowledge(X)), rule_desc('IA 0013 Label', 1))."
    plain = "% NEW_DERIVED: label/1\n" + first + "\n" + second
    annotated = first.replace(":-", ":- % stray(y), ( ]\n").replace(
        "rule_desc(", "% NEW_DERIVED: label/1\n /* rule_desc('NO', 9) ) */ rule_desc(")
    commented = "% interaction_rule((fake(X) :- bogus(X)), rule_desc('NO', 9)).\n" + annotated + "\n" + second
    def draft(text):
        raw = f"```prolog\n{text}\n```" if fenced else text
        return validator._postprocess(raw if fenced else "Here's the rule set.\n" + raw, technique, [])
    clean, marked = draft(plain), draft(commented)
    assert clean.validation_errors == marked.validation_errors == []
    assert clean.new_derived == marked.new_derived == ["label/1"]
    assert score.extract(clean.prolog_text) == score.extract(marked.prolog_text)
    assert score.extract(marked.prolog_text)[1] == {"publiclyAvailable", "designKnowledge"}
    read = parser.parse_text(commented)
    assert [r.head_predicate for r in read.rules] == ["designKnowledge", "label"]
    for r in read.rules:
        assert "\n".join(commented.splitlines()[r.line_start-1:r.line_end]) == r.raw_text
    assert any("not declared" in msg for msg in draft(commented.replace(
        "% NEW_DERIVED: label/1", "/* % NEW_DERIVED: label/1 */")).validation_errors)


def test_failed_transport_leaves_slot_pending(tmp_path, monkeypatch):
    monkeypatch.setenv(run.KEYS["gpt"], "fixture")
    def unavailable(*args):
        raise RuntimeError("request failed")
    with closing(sqlite3.connect(":memory:")) as db:
        _, prompts = blind.blind_inputs()
        run.prepare(db, tmp_path, run.protocol(prompts))
        with pytest.raises(RuntimeError, match="request failed"):
            run.collect(db, ["gpt"], prompts, call=unavailable)
        assert db.execute("SELECT count(*) FROM samples").fetchone()[0] == 0


@pytest.mark.parametrize("mode", [None, "subscription", "proxy"])
def test_keyless_cli_routes_and_resume(tmp_path, monkeypatch, mode):
    calls = []
    _, prompts = blind.blind_inputs()
    monkeypatch.setenv("CLIPROXY_API_KEY", "proxy-fixture")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "provider-must-not-leak")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr(local, "claude_cli", lambda: "claude.exe")
    def native(argv, *, input, cwd, env, **kwargs):
        assert mode == "subscription", "Default and proxy modes must never invoke a native client"
        assert "ANTHROPIC_API_KEY" not in env
        assert not list(Path(cwd).iterdir()) and not Path(cwd).is_relative_to(blind.HERE)
        if "status" in argv:
            result = {"loggedIn": True, "authMethod": "claude.ai"}
        else:
            assert input in prompts.values()
            assert argv[argv.index("--tools")+1] == ""
            assert argv[argv.index("--system-prompt")+1] == blind.SYSTEM
            assert {"--safe-mode", "--strict-mcp-config", "--no-session-persistence"} <= set(argv)
            calls.append(("claude", input))
            result = {"subtype":"success","result":"fixture","modelUsage":{"claude-sonnet-4-6":{}}}
        from types import SimpleNamespace
        return SimpleNamespace(returncode=0, stdout=json.dumps(result))
    monkeypatch.setattr(local.subprocess, "run", native)
    def send(session, method, url, *, json, headers, **kwargs):
        assert url.startswith(local.DEFAULT_URL + "/v1/")
        assert not session.trust_env and not kwargs["allow_redirects"]
        assert headers["Authorization"] == "Bearer proxy-fixture"
        if method == "GET":
            data = {"data":[{"id":i} for i in local.LOCAL_MODELS.values()]}
        else:
            provider = "gpt" if "chat/completions" in url else "claude"
            prompt = json["messages"][-1]["content"]
            assert prompt in prompts.values()
            calls.append((provider, prompt))
            data = {"model":json["model"], "id":"fixture", "usage":{}}
            if provider == "gpt":
                data["choices"] = [{"message":{"content":"fixture"}, "finish_reason":"stop"}]
            else:
                data.update(content=[{"type":"text","text":"fixture"}],stop_reason="end_turn")
        from types import SimpleNamespace
        return SimpleNamespace(status_code=200, headers={}, json=lambda: data)
    monkeypatch.setattr(local.requests.Session, "request", send)
    mode_args = ["--transport", mode] if mode else []
    monkeypatch.setattr(sys, "argv", ["run_v31", *mode_args, "--out", str(tmp_path)])
    run.main()
    run.main()
    assert Counter(calls) == {(p, s): 5 for p in run.MODELS for s in prompts.values()}
    plan = json.loads((tmp_path / "protocol.json").read_text(encoding="utf-8"))
    assert plan["transport"] == (mode or "proxy") and plan["temperature"] == "upstream default"
    if mode != "subscription":
        assert plan["routes"] == {"claude": "cliproxyapi", "gpt": "cliproxyapi"}
    assert "proxy-fixture" not in (tmp_path / "generations.jsonl").read_text(encoding="utf-8")
    assert (tmp_path / "comparison.csv").is_file()


@pytest.mark.parametrize("address", ["https://public.example/v1", "http://a:b@localhost:90",
                                     "http://127.0.0.1?key=secret", "http://localhost:80/other"])
def test_proxy_url_rejects_nonlocal_or_secret_addresses(address):
    with pytest.raises(ValueError):
        local.proxy_url(address)


def test_context_retrieves_only_documentation_from_the_holdout(monkeypatch):
    parsed, control = blind.blind_inputs()
    monkeypatch.setenv("SATVAL_CHAIN_MAP_FILE", str(score.REFERENCE.with_suffix(".xlsx")))
    messages, manifest = context.augment(parsed, control)
    assert context.augment(parsed, control) == (messages, manifest)
    rows = {r["RuleID"]: r for r in context.ChainMapLoader(parsed, path=context.WORKBOOK).records()}
    reference = score.RulesParser().parse_file(score.REFERENCE)
    assert manifest["corpus_rules"] == len(rows) == 469
    for tid in blind.CARDS:
        assert messages[tid].startswith(control[tid] + "\n\n" + context.HEADING)
        selected = manifest["selected"][tid]
        assert len({item["rule"] for item in selected}) == context.LIMIT
        assert any(item["prerequisite"] or item["consumer"] for item in selected)
        for item in selected:
            row = rows[item["rule"]]
            assert row["Description"] in messages[tid]
            for role, field in (("prerequisite", "PrereqRuleIDs"), ("consumer", "ChainsToRuleIDs")):
                if rid := item[role]:
                    assert rid in row[field].split(", ") and rows[rid]["Description"] in messages[tid]
        assert all(rule.raw_text not in messages[tid] and rule.rule_desc_text not in messages[tid]
                   for target in blind.CARDS for rule in reference.sparta_id_to_rules[target])


def test_context_cli_collects_and_compares_separate_conditions(tmp_path, monkeypatch):
    monkeypatch.setattr(run, "HERE", tmp_path)
    monkeypatch.setattr(local, "proxy_key", lambda _: "")
    monkeypatch.setattr(local, "model_list", lambda *_: list(run.CONTROL_PROXY_MODELS.values()))
    seen = []
    def sample(url, key, provider, model, prompt, limit):
        assert model == run.CONTROL_PROXY_MODELS[provider]
        tid = next(t for t in blind.CARDS if t in prompt)
        seen.append((provider, tid, prompt))
        return dict(model=model, request_id="fixture", stop_reason="stop", text=(
            "interaction_rule((designKnowledge(X) :- publiclyAvailable(X, design_config)), "
            f"rule_desc('{tid.replace('-', ' ')} Review', 1))."))
    monkeypatch.setattr(local, "proxy_sample", sample)
    monkeypatch.setattr(sys, "argv", ["run_v31", "--gpt-model", run.CONTROL_PROXY_MODELS["gpt"]])
    run.main()
    control_dir = tmp_path / "results/v31-proxy"
    snapshot = {p.name: p.read_bytes() for p in control_dir.iterdir() if p.is_file()}
    monkeypatch.setattr(sys, "argv", ["run_v31", "--condition", "context"])
    run.main()
    run.main()
    assert len(seen) == 40
    for provider in run.CONTROL_PROXY_MODELS:
        for tid in blind.CARDS:
            prompts = Counter(prompt for p,t,prompt in seen if (p,t) == (provider,tid))
            assert sorted(prompts.values()) == [5, 5]
            assert sum(context.HEADING in prompt for prompt in prompts) == 1
    exp_dir = tmp_path / "results/v31-proxy-context"
    with (exp_dir / "condition_comparison.csv").open(encoding="utf-8-sig") as stream:
        table = list(csv.DictReader(stream))
    assert len(table) == 6 and all(float(row["syntax_valid_delta"]) == 0 for row in table)
    assert {p.name: p.read_bytes() for p in control_dir.iterdir() if p.is_file()} == snapshot
    monkeypatch.setattr(sys, "argv", ["run_v31", "--condition", "context", "--out", str(control_dir)])
    with pytest.raises(SystemExit):
        run.main()


def test_workflow_inputs_only_use_the_holdout(monkeypatch):
    parsed, _ = blind.blind_inputs()
    reference = score.RulesParser(score.REFERENCE).parse()
    original = Path.open
    def guard(path, *args, **kwargs):
        assert path.resolve() != score.REFERENCE.resolve(), "full reference opened while building prompts"
        return original(path, *args, **kwargs)
    monkeypatch.setattr(Path, "open", guard)
    monkeypatch.setenv("SATVAL_CHAIN_MAP_FILE", str(score.REFERENCE.with_suffix(".context.xlsx")))
    workflow = Workflow(parsed)
    assert workflow.metadata["corpus_rules"] == 469
    for prompt in workflow.prompts.values():
        assert "Existing rule summaries (447)" in prompt
        assert all(r.raw_text not in prompt and r.rule_desc_text not in prompt
                   for tid in blind.CARDS for r in reference.sparta_id_to_rules[tid])


def test_workflow_cli_resumes_retry_and_compares_both_arms(tmp_path, monkeypatch):
    monkeypatch.setattr(run, "HERE", tmp_path)
    monkeypatch.setattr(local, "proxy_key", lambda _: "fixture")
    monkeypatch.setattr(local, "model_list", lambda *_: list(run.CONTROL_PROXY_MODELS.values()))
    network = []
    fail_once = True
    def request(url, path, key, payload):
        nonlocal fail_once
        assert key == "fixture"
        provider = "claude" if path == "/v1/messages" else "gpt"
        system = payload["system"] if provider == "claude" else payload["messages"][0]["content"]
        prompt = payload["messages"][-1]["content"]
        tid = next(t for t in blind.CARDS if t in prompt.splitlines()[0])
        production = system != blind.SYSTEM
        retry = "[Validation errors from the previous attempt]" in prompt
        if production:
            assert "describe only abstract conditions" in system.lower()
        if production and retry and fail_once:
            fail_once = False
            raise RuntimeError("simulated retry transport failure")
        network.append((provider, tid, production, retry))
        result = (f"interaction_rule((designKnowledge(X) :- publiclyAvailable(X, sample)), "
                  f"rule_desc('{tid.replace('-', ' ')} Review', 1)).")
        if production and provider == "claude" and (not retry or tid == "DE-0012"):
            result = "invalid draft"
        data = {"model": payload["model"], "id": f"sample-{len(network)}", "usage": {}}
        if provider == "claude":
            data.update(content=[{"type":"text", "text":result}], stop_reason="end_turn")
        else:
            data.update(choices=[{"message":{"content":result}, "finish_reason":"stop"}])
        return data, {}
    monkeypatch.setattr(local, "proxy_request", request)
    def cli(*args):
        monkeypatch.setattr(sys, "argv", ["run_v31", *args])
        run.main()
    cli("--condition", "baseline", "--gpt-model", run.CONTROL_PROXY_MODELS["gpt"])
    cli("--condition", "context")
    results = tmp_path / "results"
    archives = [results / "v31-proxy", results / "v31-proxy-context"]
    def snapshot():
        return {p:p.read_bytes() for root in archives for p in root.iterdir() if p.is_file()}
    before = snapshot()
    opts = ("--condition", "workflow-v2")
    for root in archives:
        with pytest.raises(SystemExit):
            cli(*opts, "--out", str(root))
    with pytest.raises(SystemExit):
        cli(*opts)
    out = results / "v31-proxy-workflow-v2"
    with closing(sqlite3.connect(out / "runs.sqlite3")) as db:
        assert db.execute("SELECT count(*) FROM workflow_attempts").fetchone()[0] == 1
        assert not db.execute("SELECT 1 FROM samples").fetchone()
    cli(*opts)
    cli(*opts)
    cli(*opts, "--score-only")
    assert snapshot() == before
    assert len(network) == 70  # 40 archived, 20 first attempts, 10 retries
    logged = [json.loads(line) for line in (out/"generations.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(logged) == 20
    for r in logged:
        assert r["text"] == r["attempts"][-1]["text"]
        assert len(r["attempts"]) == (2 if r["provider"] == "claude" else 1)
        assert bool(r["production_validation_errors"]) == (r["provider"] == "claude" and r["technique"] == "DE-0012")
    with (out/"workflow_comparison.csv").open(encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 6
    avg = next(r for r in rows if (r["provider"], r["technique"]) == ("claude", "Average"))
    assert (avg["syntax_valid_baseline"], avg["syntax_valid_context"], avg["syntax_valid_workflow-v2"]) == (
        "10/10","10/10","5/10")
    assert float(avg["syntax_valid_delta_vs_context"]) == -0.5
    assert score.read_scores(out/"first_attempt")["claude","Average"]["syntax_valid"] == "0/10"
