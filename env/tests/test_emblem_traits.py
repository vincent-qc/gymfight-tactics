"""Set 19.2 combat-side emblem effects beyond the equipped base stat lines."""
import unittest

from env.combat.engine import Combat
from env.tests.test_combat import spec

HEARTSTEEL = 'DA_Heartsteel19_Emblem'
HITMAKER = 'DA_Hitmaker19_Emblem'


def fight(roster, bias=False):
    board = [spec('DA_' + name + '19', items=items, pos=[0, i])
             for i, (name, items) in enumerate(roster)]
    if bias:
        board[0]['state'] = {'heartsteel_upgrade': True}
    return Combat([board, [spec()]])


class EmblemTraits(unittest.TestCase):
    def test_heartsteel_emblem_grants_team_durability_once(self):
        sim = fight([('Lux', [HEARTSTEEL]), ('Jax', [HEARTSTEEL]), ('Sett', [])])
        for unit in sim.living(0):
            self.assertAlmostEqual(unit.stat('durability'), .03)
        self.assertEqual(sim.living(1)[0].stat('durability'), 0)

    def test_heartsteel_bias_adds_every_bonus_only_to_holder(self):
        team = [('Lux', [HEARTSTEEL]), ('Sett', []), ('Ezreal', [])]
        normal = fight(team)
        chosen = fight(team, bias=True)
        a, b = chosen.units[0], normal.units[0]
        for stat, bonus in [('max_hp', 75), ('crit', .1), ('armor', 8), ('mr', 8),
                            ('ap', 7), ('ad', .07 * a.base_ad), ('vamp', .05),
                            ('as', .06 * a.base_as), ('durability', .03)]:
            with self.subTest(stat=stat):
                self.assertAlmostEqual(a.stat(stat) - b.stat(stat), 1.25 * bonus)
        self.assertAlmostEqual(chosen.received_heal_shield_multiplier(a), 1 + .05 * 1.25)
        self.assertEqual(chosen.units[1].stats, normal.units[1].stats)

    def test_additional_big_shot_does_not_use_normal_slot(self):
        sim = fight([('Lux', [HITMAKER]), ('Senna', [])])
        for unit, extra in zip(sim.living(0), [.25, 0]):
            self.assertAlmostEqual(unit.stat('ad') / unit.base_ad, 1 + extra + .12 + .2)

    def test_four_hitmakers_keep_two_native_big_shots(self):
        sim = fight([('Lux', [HITMAKER]), ('Senna', []), ('Xayah', []), ('Tristana', [])])
        bonuses = [round(u.stat('ad') / u.base_ad - 1, 3) for u in sim.living(0)]
        self.assertAlmostEqual(bonuses[0], .25 + .12 + .45)
        self.assertEqual(sorted(bonuses[1:]), [.12, .57, .57])

    def test_emblem_alone_does_not_activate_hitmaker(self):
        u = fight([('Lux', [HITMAKER])]).units[0]
        self.assertAlmostEqual(u.stat('ad') / u.base_ad, 1.25)
