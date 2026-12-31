import unittest

from env.combat.augments import recommended
from env.combat.engine import Combat
from env.tests.test_combat import spec


PRAYER = 'DA_Heavenscale19_HeavenlyPrayer'


def holder(*equipment, champion='DA_Janna19', seed=0):
    boards = [[spec(champion, items=list(equipment))], [spec()]]
    return Combat(boards, traits=False, seed=seed).units[0]


class SpecialItemTests(unittest.TestCase):
    def test_prayer_roll_matches_equipped_item(self):
        rolls = set()
        for seed in range(12):
            u = holder(PRAYER, seed=seed)
            self.assertEqual(u.initial_items, [PRAYER])
            scroll, child = u.items
            self.assertEqual(scroll, PRAYER)
            self.assertIn(child, recommended(u))
            rolls.add(child)
            direct = holder(child, seed=seed)
            self.assertEqual(u.stats, direct.stats)
            self.assertEqual(u.mana, direct.mana)
        self.assertGreater(len(rolls), 1)

    def test_prayer_requires_gu_feng_and_space(self):
        self.assertEqual(holder(PRAYER, champion='DA_Sett19').items, [PRAYER])
        full = [PRAYER, 'DA_WarmogsArmor', 'DA_Deathblade']
        self.assertEqual(holder(*full).items, full)

    def test_portal_health(self):
        self.assertEqual(holder('DA_ZZRotPortal').hp, holder().hp + 150)

    def test_beast_holder_stats(self):
        base = holder()
        beast = holder('DA_Heavenscale19_DangerousItem')
        for stat, bonus in [('ad', base.base_ad * .2), ('ap', 20),
                            ('vamp', .15), ('mana_regen', 3)]:
            self.assertAlmostEqual(beast.stat(stat), base.stat(stat) + bonus)
