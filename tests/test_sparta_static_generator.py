import copy
import json
from pathlib import Path
import unittest

from sparta_rules.static_generator import generate_static


ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "tests" / "fixtures" / "legacy" / "sparta_static_demo"


def fixture():
    return (json.loads((DEMO / "system.json").read_text(encoding="utf-8")),
            json.loads((DEMO / "settings.json").read_text(encoding="utf-8")))


class StaticGeneratorTests(unittest.TestCase):
    def test_ground_route_requires_same_content_and_forwarder(self):
        system, settings = fixture()
        facts = generate_static(system, settings)
        routes = [args for pred, args in facts.facts if pred == "groundPath" and
                  args[0] == "user_terminal" and args[1] == "gs_comms"]
        self.assertEqual(len(routes), 1)
        self.assertTrue(facts.has("carries", routes[0][2], "command"))
        self.assertFalse(any(pred == "link" and args[0] == "user_terminal" and
                             args[1] == "gs_comms" for pred, args in facts.facts))
        self.assertFalse(any(args[3] == "rf_frame" for pred, args in facts.facts if pred == "link"))
        changed = copy.deepcopy(system)
        changed["units"][1]["functions"] = []
        no_forward = generate_static(changed, settings)
        self.assertFalse(any(pred == "groundPath" and args[0] == "user_terminal" and
                             args[1] == "gs_comms" for pred, args in no_forward.facts))
        changed = copy.deepcopy(system)
        changed["flows"][1]["carries"] = ["telemetry"]
        no_common = generate_static(changed, settings)
        self.assertFalse(any(pred == "groundPath" and args[0] == "user_terminal" and
                             args[1] == "gs_comms" for pred, args in no_common.facts))

    def test_rf_and_physical_need_calculated_evidence(self):
        system, settings = fixture()
        base = generate_static(system, settings)
        self.assertFalse(any(pred == "physicalOpportunity" for pred, _ in base.facts))
        self.assertFalse(any(pred == "link" and args[2] == "uplink_main"
                             for pred, args in base.facts))
        calculated = {"links": {"uplink_main": {"capabilities": ["rf_signal", "rf_frame"],
                                               "evidence": {"first_frame_utc": "known"}}}}
        facts = generate_static(system, settings, calculated)
        self.assertTrue(facts.has("link", "gs_comms", "sat_comms", "uplink_main", "rf_frame"))
        self.assertIn("attackGoal(impact(sat_main,'IMP-0007')).", facts.prolog(settings["goal"]))
        self.assertNotIn("sideChannelObservable", facts.prolog())

    def test_unknown_endpoint_rejected(self):
        system, settings = fixture()
        system["flows"][0]["to"] = "missing_node"
        with self.assertRaises(ValueError):
            generate_static(system, settings)

    def test_goal_and_resource_scope_are_concrete(self):
        system, settings = fixture()
        settings["goal"]["target"] = "not_drawn"
        with self.assertRaisesRegex(ValueError, "Goal target"):
            generate_static(system, settings)
        system, settings = fixture()
        settings["attacker"]["procurement_options"] = [{"id": "att_tx",
            "provider": "provider_a", "type": "rf_transmitter"}]
        with self.assertRaisesRegex(ValueError, "both initially controlled"):
            generate_static(system, settings)

    def test_jammer_cannot_become_frame_sender(self):
        system, settings = fixture()
        settings["attacker"]["initial_control"][0]["type"] = "jammer"
        with self.assertRaises(ValueError):
            generate_static(system, settings, {"attacker_links": [{
                "resource": "att_tx", "flow": "uplink_main", "capability": "rf_frame",
                "evidence": {"first_contact_utc": "known"}}]})

    def test_downlink_jammer_targets_ground_receiver(self):
        system, settings = fixture()
        settings["attacker"]["initial_control"].append({"id": "jammer_a", "type": "jammer"})
        facts = generate_static(system, settings, {"attacker_links": [{
            "resource": "jammer_a", "flow": "downlink_main", "capability": "rf_signal",
            "evidence": {"first_contact_utc": "verified_overlap"}}]})
        self.assertTrue(facts.has("link", "jammer_a", "gs_comms", "downlink_main", "rf_signal"))
        self.assertFalse(facts.has("link", "sat_comms", "jammer_a", "downlink_main", "rf_signal"))

    def test_attacker_mount_is_static_structure_not_dfd_actor(self):
        system, settings = fixture()
        settings["attacker"]["initial_control"].extend([
            {"id": "rogue_sat", "type": "satellite"},
            {"id": "em_rx", "type": "em_receiver"},
        ])
        settings["attacker"]["mounted_equipment"] = [
            {"instrument": "em_rx", "platform": "rogue_sat"}]
        facts = generate_static(system, settings)
        self.assertTrue(facts.has("componentOf", "em_rx", "rogue_sat"))
        self.assertFalse(facts.has("asset", "rogue_sat", "satellite"))
        self.assertNotIn("sideChannelObservable", facts.prolog())


if __name__ == "__main__":
    unittest.main()
