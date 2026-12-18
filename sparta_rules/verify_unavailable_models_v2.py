"""Ensure unsupported PNT and sensor-FOV branches fail closed in production."""
from __future__ import annotations

import json
from pathlib import Path

from sparta_rules.build_real_orbit_fixture_v2 import model, OUT
from sparta_rules.static_generator import compute_orbit_calculations, generate_static

ROOT = Path(__file__).resolve().parents[1]
SCENARIO = ROOT / "tests/fixtures/legacy/sparta_static_demo/multi_station_scenario.yaml"


def main() -> None:
    system, settings = model()
    system["assets"].append({"id": "navigation_source", "kind": "environment"})
    system["units"].extend([
        {"id": "pnt_receiver", "asset": "sat_main", "roles": ["pnt_receiver"],
         "stencil": "Space Segment PNT Payload Module Process"},
        {"id": "early_sensor", "asset": "sat_main", "roles": ["early_warning_sensor"],
         "stencil": "Space Segment Scientific Payload Module Process"},
    ])
    system["flows"].append({"id": "pnt_signal", "from": "navigation_source",
                            "to": "pnt_receiver", "kind": "environment_signal",
                            "stencil": "Space Environment Signals", "carries": ["pnt"], "band": "L1"})
    settings["attacker"]["initial_control"].extend([
        {"id": "pnt_spoofer", "type": "pnt_spoofer", "bands": ["L1"]},
        {"id": "decoy", "type": "decoy"},
    ])
    settings["attacker_rf_targets"].append({"resource": "pnt_spoofer", "flow": "pnt_signal"})
    settings["physical_requests"] = [{"resource": "decoy", "target": "early_sensor",
                                      "kind": "sensor_field_of_view", "location": "attacker_site",
                                      "max_range_km": 100000}]
    calculations = compute_orbit_calculations(system, settings, SCENARIO)
    unresolved = {row["reason"] for row in calculations["unresolved"]}
    assert "pnt_receiver_signal_model_not_available" in unresolved, unresolved
    assert "sensor_pointing_fov_model_not_available" in unresolved, unresolved
    facts = generate_static(system, settings, calculations)
    assert not facts.has("link", "pnt_spoofer", "pnt_receiver", "pnt_signal", "rf_signal")
    assert not facts.has("physicalOpportunity", "decoy", "early_sensor", "sensor_field_of_view")
    report = {"blocked_rule_ids": ["V2-0286", "V2-0287", "V2-0297"],
              "unresolved": calculations["unresolved"],
              "forbidden_facts_absent": True,
              "orbit_scenario": str(SCENARIO.relative_to(ROOT))}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "unavailable_models.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("PNT receiver and sensor FOV branches correctly left unresolved")


if __name__ == "__main__":
    main()
