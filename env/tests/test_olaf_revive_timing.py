"""Olaf's passive drain starts after the lethal hit, independent of tick order."""
import unittest

from env.tests.test_olaf_decay import duel
from env.tests.test_mechanics import advance


class OlafReviveTimingTests(unittest.TestCase):
    def test_queued_revive_does_not_drain_the_preceding_interval(self):
        sim = duel()
        olaf, enemy = sim.units
        for unit in sim.units:
            unit.next_action = 10
        maximum = olaf.stat('max_hp')
        sim.later(sim.dt, lambda: sim.damage(enemy, olaf, maximum, 'true'))
        sim.step()
        self.assertAlmostEqual(olaf.hp, maximum / 9)
        for pulse in range(2, 10):
            advance(sim, sim.dt + (pulse - 1) * .1)
            self.assertAlmostEqual(olaf.hp, maximum * pulse / 9)
        advance(sim, 2)
        self.assertAlmostEqual(olaf.hp, maximum)
        sim.step()
        self.assertAlmostEqual(olaf.hp, maximum - 71.5)

    def test_refill_preserves_damage_and_delays_the_next_attack(self):
        sim = duel()
        olaf, enemy = sim.units
        enemy.next_action = 10
        sim.damage(enemy, olaf, olaf.hp, 'true')
        sim.step()
        self.assertAlmostEqual(olaf.hp, 650 / 9)
        sim.damage(enemy, olaf, 35, 'true')
        advance(sim, .8)
        self.assertAlmostEqual(olaf.hp, 615)
        advance(sim, 1.5)
        self.assertFalse(any(e['kind'] in ('attack_start', 'move') for e in sim.events))
        sim.step()
        self.assertTrue(any(e['kind'] == 'move' for e in sim.events))

    def test_coarse_steps_preserve_each_refill_and_drain(self):
        for dt in (.05, .1, .17, .25):
            with self.subTest(dt=dt):
                sim = duel(dt=dt)
                olaf, enemy = sim.units
                olaf.next_action = enemy.next_action = 10
                sim.damage(enemy, olaf, olaf.hp, 'true')
                advance(sim, .5)
                self.assertAlmostEqual(olaf.hp, 650 * 6 / 9)
                advance(sim, 1.75)
                self.assertAlmostEqual(olaf.hp, 650)
                for tick in range(1, 10):
                    advance(sim, 1.5 + tick * .5)
                    self.assertAlmostEqual(olaf.hp, 650 - tick * 71.5)
                advance(sim, 6.5)
                self.assertFalse(olaf.alive)

    def test_revive_interrupts_a_pending_attack(self):
        sim = duel()
        olaf, enemy = sim.units
        olaf.pos, enemy.pos = (3, 3), (4, 3)
        enemy.next_action = 10
        sim.step()
        self.assertEqual(olaf.action_kind, 'attack')
        sim.damage(enemy, olaf, olaf.hp, 'true')
        advance(sim, 1.55)
        self.assertEqual(enemy.hp, enemy.stat('max_hp'))
        advance(sim, 2.3)
        self.assertLess(enemy.hp, enemy.stat('max_hp'))
