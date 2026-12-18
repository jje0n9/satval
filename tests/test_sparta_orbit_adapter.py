"""Optional Orekit integration checks; set SPARTA_RUN_ORBIT_TESTS=1 to run."""
import copy
import json
import os
from pathlib import Path
import unittest

from sparta_rules.static_generator import compute_orbit_calculations, generate_static


ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "tests" / "fixtures" / "legacy" / "sparta_static_demo"
ORBIT = ROOT / "tests" / "fixtures" / "legacy" / "e01_rf_replay_from_scratch" / "scenario.yaml"


@unittest.skipUnless(os.getenv("SPARTA_RUN_ORBIT_TESTS") == "1", "Orekit integration opt-in")
class OrbitAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.system = json.loads((DEMO / "system.json").read_text(encoding="utf-8"))
        cls.settings = json.loads((DEMO / "settings.json").read_text(encoding="utf-8"))

    def test_real_rf_contact_and_station_operation(self):
        calculated = compute_orbit_calculations(self.system, self.settings, ORBIT)
        facts = generate_static(self.system, self.settings, calculated)
        self.assertTrue(facts.has("link", "gs_comms", "sat_comms", "uplink_main", "rf_frame"))
        self.assertTrue(facts.has("link", "sat_comms", "gs_comms", "downlink_main", "rf_frame"))
        no_operations = copy.deepcopy(self.settings)
        no_operations["station_operations"] = []
        missing = compute_orbit_calculations(self.system, no_operations, ORBIT)
        self.assertNotIn("uplink_main", missing["links"])
        self.assertTrue(any(item["reason"] == "no_station_operation_window"
                            for item in missing["unresolved"]))

    def test_real_physical_opportunity_requires_equipment_and_exposure(self):
        system, settings = copy.deepcopy(self.system), copy.deepcopy(self.settings)
        settings["attacker"]["initial_control"].append({"id": "laser_a", "type": "laser"})
        settings["physical_requests"] = [{
            "resource": "laser_a", "target": "sat_comms", "kind": "laser_exposure",
            "location": "attacker_site", "pointing_target": "sat_comms",
            "max_range_km": 3000,
        }]
        computed = compute_orbit_calculations(system, settings, ORBIT)
        self.assertTrue(any(item["kind"] == "laser_exposure" for item in computed["physical"]))
        settings["physical_requests"][0]["pointing_target"] = "cdh"
        blocked = compute_orbit_calculations(system, settings, ORBIT)
        self.assertFalse(blocked["physical"])
        self.assertTrue(any(item["reason"] == "target_tracking_not_modeled"
                            for item in blocked["unresolved"]))
        settings["attacker"]["initial_control"].append({"id": "em_rx", "type": "em_receiver"})
        settings["physical_requests"] = [{
            "resource": "em_rx", "target": "cdh", "kind": "em_observation",
            "location": "attacker_site", "required_interface": "em_exposure",
            "max_range_km": 3000,
        }]
        no_exposure = compute_orbit_calculations(system, settings, ORBIT)
        self.assertFalse(no_exposure["physical"])
        self.assertTrue(any(item["reason"] == "target_interface_not_modeled"
                            for item in no_exposure["unresolved"]))
        next(cdh for cdh in system["units"] if cdh["id"] == "cdh")["interfaces"] = ["em_exposure"]
        with_exposure = compute_orbit_calculations(system, settings, ORBIT)
        self.assertTrue(any(item["kind"] == "em_observation" for item in with_exposure["physical"]))
        facts = generate_static(system, settings, with_exposure)
        self.assertTrue(facts.has("physicalOpportunity", "em_rx", "cdh", "em_observation"))
        self.assertNotIn("sideChannelObservable", facts.prolog())

    def test_multiple_stations_use_selected_flow_and_operation(self):
        system, settings = copy.deepcopy(self.system), copy.deepcopy(self.settings)
        system["assets"].append({"id": "backup_gs", "kind": "ground_station"})
        system["units"].append({"id": "backup_comms", "asset": "backup_gs", "roles": ["com"]})
        system["flows"].append({"id": "backup_uplink", "from": "backup_comms",
                                "to": "sat_comms", "kind": "uplink", "carries": ["command"]})
        system["ground_roles"].append({"station": "backup_gs", "satellite": "sat_main",
                                       "role": "backup"})
        scenario = DEMO / "multi_station_scenario.yaml"
        no_backup = compute_orbit_calculations(system, settings, scenario)
        self.assertNotIn("backup_uplink", no_backup["links"])
        settings["station_operations"].append({
            "station": "backup_gs", "satellite": "sat_main",
            "start_utc": "2026-05-14T00:00:00Z", "end_utc": "2026-05-14T12:00:00Z"})
        active = compute_orbit_calculations(system, settings, scenario)
        self.assertIn("backup_uplink", active["links"])
        facts = generate_static(system, settings, active)
        self.assertTrue(facts.has("link", "backup_comms", "sat_comms", "backup_uplink", "rf_frame"))

    def test_downlink_jammer_contact_overlaps_station_reception(self):
        settings = copy.deepcopy(self.settings)
        settings["attacker"]["initial_control"].append({"id": "jammer_a", "type": "jammer"})
        settings["attacker_rf_targets"].append({"resource": "jammer_a", "flow": "downlink_main"})
        scenario = DEMO / "colocated_jammer_scenario.yaml"
        calculated = compute_orbit_calculations(self.system, settings, scenario)
        facts = generate_static(self.system, settings, calculated)
        self.assertTrue(facts.has("link", "jammer_a", "gs_comms", "downlink_main", "rf_signal"))
        self.assertFalse(facts.has("link", "jammer_a", "gs_comms", "downlink_main", "rf_frame"))
        inactive = copy.deepcopy(settings)
        inactive["station_operations"] = []
        absent = compute_orbit_calculations(self.system, inactive, scenario)
        self.assertFalse(any(item["resource"] == "jammer_a" for item in absent["attacker_links"]))


if __name__ == "__main__":
    unittest.main()
