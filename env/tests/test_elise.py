"""Elise aims at the damage leader but Cocoon stops at its first collision."""
import unittest
from env.combat.engine import Combat, Unit
from env.tests.test_combat import spec


class EliseWebTests(unittest.TestCase):
    def fixture(self, star=1):
        sim = Combat([[spec('DA_Elise19', star)], [
            spec('DA_Ziggs19', pos=[0, 1]), spec('DA_Gnar19', pos=[3, 0])]], traits=False)
        caster, blocker, carry = sim.units
        caster.pos = (3, 0)
        blocker.pos = (3, 2)
        carry.pos = (3, 5)
        caster.stats.update(ap=100, crit=0, amp=0)
        for unit in (blocker, carry):
            unit.stats.update(max_hp=5000, mr=0, durability=0)
            unit.hp = 5000
        blocker.damage = 1
        carry.damage = 100
        return sim, caster, blocker, carry

    def cast(self, sim, caster, current_target):
        sim.invoke(caster, 'on_cast', current_target)

    def test_web_aims_at_damage_leader_but_hits_and_stuns_first_unit(self):
        for star, damage in ((1, 90), (2, 135)):
            with self.subTest(star=star):
                sim, caster, blocker, carry = self.fixture(star)
                self.cast(sim, caster, blocker)
                self.assertEqual(blocker.hp, 5000 - damage)
                self.assertEqual(carry.hp, 5000)
                self.assertEqual(blocker.status.get('stun'), 1.5)
                self.assertNotIn('stun', carry.status)
                collision = next(e for e in sim.events if e['kind'] == 'projectile_collision')
                self.assertEqual(collision['aimed_target'], carry.uid)
                self.assertEqual(collision['target'], blocker.uid)

    def test_off_path_enemy_does_not_intercept(self):
        sim, caster, blocker, carry = self.fixture()
        blocker.pos = (4, 2)
        self.cast(sim, caster, blocker)
        self.assertEqual(blocker.hp, 5000)
        self.assertNotIn('stun', blocker.status)
        self.assertEqual(carry.hp, 4910)
        self.assertEqual(carry.status.get('stun'), 1.5)

    def test_untargetable_enemy_does_not_intercept(self):
        sim, caster, blocker, carry = self.fixture()
        blocker.status['untargetable'] = 10
        self.cast(sim, caster, blocker)
        self.assertEqual(blocker.hp, 5000)
        self.assertNotIn('stun', blocker.status)
        self.assertEqual(carry.hp, 4910)

    def test_shielded_enemy_still_intercepts(self):
        sim, caster, blocker, carry = self.fixture()
        sim.shield(blocker, 1000)
        self.cast(sim, caster, carry)
        self.assertEqual(blocker.hp, 5000)
        self.assertEqual(sum(shield[1] for shield in blocker.shields), 910)
        self.assertEqual(carry.hp, 5000)
        self.assertEqual(blocker.status.get('stun'), 1.5)

    def test_cc_immune_enemy_still_intercepts_damage(self):
        sim, caster, blocker, carry = self.fixture()
        blocker.status['immune'] = 10
        self.cast(sim, caster, carry)
        self.assertEqual(blocker.hp, 4910)
        self.assertNotIn('stun', blocker.status)
        self.assertEqual(carry.hp, 5000)

    def test_lethal_hit_stops_without_overflow_or_stun_on_dead_actor(self):
        sim, caster, blocker, carry = self.fixture()
        blocker.hp = 1
        self.cast(sim, caster, carry)
        self.assertFalse(blocker.alive)
        self.assertEqual(carry.hp, 5000)
        self.assertNotIn('stun', carry.status)

    def test_nearest_intersection_wins_with_multiple_blockers(self):
        sim, caster, blocker, carry = self.fixture()
        middle = Unit(spec('DA_Ziggs19', pos=[2, 0]), 1, '1:2')
        middle.pos = (3, 3)
        middle.stats.update(max_hp=5000, mr=0, durability=0)
        middle.hp = 5000
        sim.units.append(middle)
        self.cast(sim, caster, carry)
        self.assertEqual(blocker.hp, 4910)
        self.assertEqual(middle.hp, 5000)
        self.assertEqual(carry.hp, 5000)

    def test_transformation_and_subsequent_heal_are_preserved(self):
        sim, caster, blocker, carry = self.fixture()
        before = caster.stat('max_hp')
        self.cast(sim, caster, carry)
        self.assertTrue(caster.champion_state['spider_form'])
        self.assertEqual(caster.stat('max_hp'), before + 280)
        caster.hp = 600
        self.cast(sim, caster, carry)
        self.assertEqual(caster.stat('max_hp'), before + 280)
        self.assertEqual(caster.hp, 830)
        self.assertEqual(blocker.hp, 4820)
        self.assertEqual(carry.hp, 5000)


if __name__ == '__main__':
    unittest.main()
