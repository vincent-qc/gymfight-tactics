"""Olaf's passive drain starts after the lethal hit, independent of tick order."""
import unittest

from env.tests.test_olaf_decay import duel


class OlafReviveTimingTests(unittest.TestCase):
    def test_queued_revive_does_not_drain_the_preceding_interval(self):
        sim = duel()
        olaf, enemy = sim.units
        for unit in sim.units:
            unit.next_action = 10
        maximum = olaf.stat('max_hp')
        sim.later(sim.dt, lambda: sim.damage(enemy, olaf, maximum, 'true'))
        sim.step()
        self.assertEqual(olaf.hp, maximum)
        for _ in range(round(1 / sim.dt)):
            sim.step()
        self.assertAlmostEqual(olaf.hp, maximum * .78)

    def test_revive_after_tick_does_not_skip_next_interval(self):
        sim = duel()
        olaf, enemy = sim.units
        sim.damage(enemy, olaf, olaf.hp, 'true')
        sim.step()
        self.assertAlmostEqual(olaf.hp, olaf.stat('max_hp') * (1 - .22 * sim.dt))
