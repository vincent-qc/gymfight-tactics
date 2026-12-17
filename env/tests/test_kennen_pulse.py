"""Timing of Kennen's once-per-second adjacent damage."""
import unittest

from env.combat.engine import Combat
from env.tests.test_combat import spec


class KennenPulseTests(unittest.TestCase):
    def test_first_zap_waits_one_second_even_when_already_adjacent(self):
        boards = [[spec("DA_Kennen19", star=2)], [spec("DA_Swain19")]]
        for attack in (True, False):
            with self.subTest(attack=attack):
                sim = Combat(boards, max_time=2.1, traits=False)
                if not attack:
                    for unit in sim.units:
                        unit.next_action = 5
                hits = [e for e in sim.run()["events"]
                        if e["kind"] == "damage" and e["source"] == "0:0"]
                self.assertEqual([e["t"] for e in hits if e["label"] == "passive"], [1, 2])
                self.assertEqual(any(e["label"] == "attack" for e in hits), attack)

    def test_entering_range_does_not_recover_a_missed_zap(self):
        boards = [[spec("DA_Kennen19")], [spec("DA_Swain19", pos=[3, 3])]]
        sim = Combat(boards, max_time=2.1, traits=False)
        for unit in sim.units:
            unit.next_action = 5
        while sim.t < 1.25:
            sim.step()
        sim.units[1].pos = (4, 3)
        sim.run()
        self.assertEqual([e["t"] for e in sim.events if e.get("label") == "passive"], [2])
