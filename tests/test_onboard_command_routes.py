import pytest

from sparta_rules.static_generator import generate_static


def command_dfd():
    names = ["c1", "relay1", "cdh1", "relay2", "payload1", "monitor"]
    units = [{"id": name, "asset": "s1"} for name in names]
    for unit in units:
        if unit["id"].startswith("relay"):
            unit["functions"] = ["data_forward"]
    units[2]["roles"] = ["cdh"]
    units[4]["roles"] = ["payload"]
    flows = [
        {"id": f"bus{i}", "from": start, "to": end, "kind": "intra_segment", "carries": ["command"]}
        for i, (start, end) in enumerate(zip(names[:4], names[1:5]), 1)
    ]
    return {"assets": [{"id": "s1", "kind": "satellite"}, {"id": "s2", "kind": "satellite"}],
            "units": units, "flows": flows}


def paths(system):
    return {tuple(source["flows"]): tuple(source["nodes"])
            for (pred, _), sources in generate_static(system, {}).facts.items()
            if pred == "onboardCommandRoute" for source in sources}


def test_same_spacecraft_relay_and_flow_evidence():
    assert paths(command_dfd()) == {
        ("bus1", "bus2"): ("c1", "relay1", "cdh1"),
        ("bus3", "bus4"): ("cdh1", "relay2", "payload1"),
    }


def test_only_matching_declared_branch_is_used():
    system = command_dfd()
    system["flows"].append(dict(system["flows"][1], id="monitorflow", to="monitor"))
    assert ("bus1", "bus2") not in paths(system)
    system["flows"][0]["command_routes"] = [["bus2", "bus3", "bus4"]]
    used = paths(system)
    assert ("bus1", "bus2") in used and ("bus3", "bus4") in used
    assert all("monitorflow" not in key for key in used)


@pytest.mark.parametrize("change", ["foreign", "no_command", "no_forward", "reverse"])
def test_unknown_or_broken_leg_is_not_an_automatic_route(change):
    system = command_dfd()
    if change == "foreign":
        system["units"][1]["asset"] = "s2"
    if change == "no_command":
        system["flows"][1]["carries"] = ["telemetry"]
    if change == "no_forward":
        system["units"][1]["functions"] = []
    if change == "reverse":
        f = system["flows"][1]
        f["from"], f["to"] = f["to"], f["from"]
    assert ("bus1", "bus2") not in paths(system)
    assert ("bus3", "bus4") in paths(system)


@pytest.mark.parametrize("invalid", ["reversed", "unknown", "foreign", "noncommand", "cycle"])
def test_explicit_route_is_validated(invalid):
    system = command_dfd()
    if invalid == "foreign":
        system["units"][1]["asset"] = "s2"
    elif invalid == "noncommand":
        system["flows"][1]["carries"] = ["telemetry"]
    elif invalid == "cycle":
        system["flows"][1]["to"] = "c1"
    tail = {"reversed": ["bus3", "bus2"], "unknown": ["absent"]}.get(invalid, ["bus2"])
    system["flows"][0]["command_routes"] = [tail]
    with pytest.raises(ValueError, match="command route"):
        paths(system)


def test_old_models_keep_their_direct_flows():
    system = command_dfd()
    system["flows"] = []
    assert not paths(system)
    system["flows"].append({"id": "direct", "from": "c1", "to": "cdh1", "kind": "generic", "carries": ["command"]})
    facts = generate_static(system, {})
    assert facts.has("flow", "direct", "c1", "cdh1")
    assert not paths(system)
