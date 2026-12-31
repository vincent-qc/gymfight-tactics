"""Independent arithmetic checks for the concrete source equations."""
import heapq
import unittest
from env.combat.engine import Combat
from env.tests.test_combat import spec


class FormulaTests(unittest.TestCase):
    def duel(self, champion, star=1):
        sim = Combat([[spec(champion, star)], [spec('DA_Sett19')]], traits=False)
        target = sim.units[1]
        target.stats.update(max_hp=50000, armor=0, mr=0, durability=0)
        target.hp = target.stat('max_hp')
        return sim, sim.units[0], target

    def test_star_scaling(self):
        sim, unit, _ = self.duel('DA_Jax19', 3)
        self.assertAlmostEqual(unit.stat('max_hp'), 750 * 1.8 ** 2)
        self.assertAlmostEqual(unit.stat('ad'), 15 * 1.5 ** 2)

    def test_jax_ap_packets_and_damage_heal(self):
        for star, coefficient in ((1, 190), (2, 285), (3, 450)):
            with self.subTest(star=star):
                sim, unit, target = self.duel('DA_Jax19', star)
                unit.stats.update(ap=150, crit=0)
                unit.hp = 100
                before = target.hp
                sim.invoke(unit, 'on_cast', target)
                self.assertAlmostEqual(before - target.hp, coefficient * 1.5)
                self.assertAlmostEqual(unit.hp, 100 + coefficient * 1.5 * .2)

    def test_sett_hybrid_heal_and_two_hp_hits(self):
        sim, unit, target = self.duel('DA_Sett19', 2)
        unit.stats.update(ap=150, crit=0)
        unit.hp = 100
        max_hp = unit.stat('max_hp')
        before = target.hp
        sim.invoke(unit, 'on_cast', target)
        self.assertAlmostEqual(unit.hp, 100 + 210 * 1.5 + .04 * max_hp)
        self.assertAlmostEqual(before - target.hp, .07 * max_hp)
        while sim.queue:
            when, _, callback = heapq.heappop(sim.queue)
            sim.t = when
            callback()
        self.assertAlmostEqual(before - target.hp, 2 * .07 * max_hp)

    def test_olaf_hybrid_attack_heal(self):
        sim, unit, target = self.duel('DA_Olaf19', 2)
        unit.stats['ap'] = 150
        unit.hp = 100
        sim.invoke(unit, 'on_attack', target)
        self.assertAlmostEqual(unit.hp, 100 + 16 * 1.5 + .01 * unit.stat('max_hp'))

    def test_critical_multiplier_and_excess_chance(self):
        sim, unit, target = self.duel('DA_Jax19')
        unit.stats.update(crit=1, crit_mult=1.4)
        self.assertAlmostEqual(sim.damage(unit, target, 100, label='attack'), 140)
        unit.stats['crit'] = 1.4
        self.assertAlmostEqual(sim.damage(unit, target, 100, label='attack'), 160)


if __name__ == '__main__':
    unittest.main()
