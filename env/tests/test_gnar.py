"""Gnar's source AP-scaled third-attack speed gain."""
import unittest

from env.combat.engine import Combat
from env.tests.test_combat import spec


class GnarTests(unittest.TestCase):
    def fixture(self, ap):
        sim = Combat([[spec('DA_Gnar19')], [spec('DA_Alistar19', 3)]], traits=False)
        unit, enemy = sim.units
        unit.stats.update(ap=ap, crit=0)
        return sim, unit, enemy

    def test_third_attack_speed_gain_scales_with_current_ap(self):
        for ap in [0, 50, 100, 200]:
            with self.subTest(ap=ap):
                sim, unit, enemy = self.fixture(ap)
                unit.attacks = 3
                before = unit.stat('as')
                sim.invoke(unit, 'on_attack', enemy)
                self.assertAlmostEqual(unit.stat('as') - before, unit.base_as * .09 * ap / 100)

    def test_other_attacks_do_not_grant_speed(self):
        for attacks in [1, 2, 4, 5]:
            with self.subTest(attacks=attacks):
                sim, unit, enemy = self.fixture(200)
                unit.attacks = attacks
                before = unit.stat('as')
                sim.invoke(unit, 'on_attack', enemy)
                self.assertEqual(unit.stat('as'), before)

    def test_later_third_attack_uses_changed_ap_and_accumulates(self):
        sim, unit, enemy = self.fixture(100)
        before = unit.stat('as')
        unit.attacks = 3
        sim.invoke(unit, 'on_attack', enemy)
        unit.stats['ap'] = 200
        unit.attacks = 6
        sim.invoke(unit, 'on_attack', enemy)
        self.assertAlmostEqual(unit.stat('as') - before, unit.base_as * .09 * 3)


if __name__ == '__main__':
    unittest.main()
