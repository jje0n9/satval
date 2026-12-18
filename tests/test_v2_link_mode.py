"""The scenario link switch changes mission evidence, not attacker reachability."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from satval_web.v2 import Inputs, inputs


def payload(mode):
    system = {
        "assets": [
            {"id": "station", "kind": "ground_station"},
            {"id": "sat_a", "kind": "satellite"},
            {"id": "sat_b", "kind": "satellite"},
        ],
        "units": [
            {"id": "ground_radio", "asset": "station"},
            {"id": "comms_a", "asset": "sat_a", "roles": ["com"], "functions": ["command_receive"]},
            {"id": "comms_b", "asset": "sat_b", "roles": ["com"]},
        ],
        "flows": [
            {"id": "up", "from": "ground_radio", "to": "comms_a", "kind": "uplink", "carries": ["command"]},
            {"id": "cross", "from": "comms_a", "to": "comms_b", "kind": "crosslink", "carries": ["telemetry"]},
        ],
    }
    settings = {
        "link_mode": mode,
        "entry_points": ["ground_radio"],
        "initial_modes": {},
        "attacker": {"initial_control": []},
        "goal": {"target": "sat_a", "technique": "IMP-0011"},
    }
    return Inputs(system=system, settings=settings, orbit=None)


class LinkModeTests(unittest.TestCase):
    def evaluate(self, mode):
        with TemporaryDirectory() as temporary:
            return inputs(payload(mode), Path(temporary))

    def test_off_uses_drawn_mission_links_without_attacker_contacts(self):
        static, facts, notes, rows = self.evaluate("off")
        self.assertIn("link(ground_radio,comms_a,up,rf_frame).", static)
        self.assertIn("link(comms_a,comms_b,cross,rf_frame).", static)
        self.assertFalse(any(p == "link" and args[0] not in {"ground_radio", "comms_a"}
                             for p, args in facts.facts))
        self.assertEqual({row["reason"] for row in rows}, {"dfd_only_link"})
        self.assertTrue(any("without contact calculation" in note for note in notes))

    def test_on_without_orbit_does_not_certify_links(self):
        static, facts, _, rows = self.evaluate("on")
        self.assertFalse(any(p == "link" for p, _ in facts.facts))
        self.assertNotIn("link(ground_radio,comms_a,up,rf_frame).", static)
        self.assertEqual({row["reason"] for row in rows}, {"missing_orbit_profile"})

    def test_off_attacker_contacts_need_two_separate_explicit_assumptions(self):
        given = payload("off")
        given.settings["attacker"]["initial_control"] = [
            {"id": "receiver", "type": "rf_receiver"},
            {"id": "transmitter", "type": "rf_transmitter"},
        ]
        given.settings["attacker_rf_targets"] = [
            {"resource": "receiver", "flow": "up", "assumed_reach": True},
            {"resource": "transmitter", "flow": "up", "assumed_reach": True},
        ]
        with TemporaryDirectory() as temporary:
            static, _, notes, _ = inputs(given, Path(temporary))
        self.assertIn("link(ground_radio,receiver,up,rf_frame).", static)
        self.assertIn("link(transmitter,comms_a,up,rf_frame).", static)
        self.assertTrue(any("explicit attacker assumptions" in note for note in notes))
        given.settings["attacker_rf_targets"][0]["assumed_reach"] = False
        with TemporaryDirectory() as temporary:
            static, _, _, _ = inputs(given, Path(temporary))
        self.assertNotIn("link(ground_radio,receiver,up,rf_frame).", static)
        self.assertIn("link(transmitter,comms_a,up,rf_frame).", static)

    def test_off_rejects_unsupported_attacker_contact(self):
        given = payload("off")
        given.settings["attacker"]["initial_control"] = [{"id": "receiver", "type": "rf_receiver"}]
        given.settings["attacker_rf_targets"] = [
            {"resource": "receiver", "flow": "cross", "assumed_reach": True},
        ]
        with TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError, "uplink"):
                inputs(given, Path(temporary))

    def test_unknown_mode_is_rejected(self):
        with TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError, "ON or OFF"):
                inputs(payload("unknown"), Path(temporary))


if __name__ == "__main__":
    unittest.main()
