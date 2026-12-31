import unittest

from env.combat.augments import recommended
from env.combat.engine import Combat
from env.game.engine import Match
from env.game.state import IllegalAction
from env.tests.test_combat import spec


PRAYER = 'DA_Heavenscale19_HeavenlyPrayer'
BEAST = 'DA_Heavenscale19_DangerousItem'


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

    def test_scroll_eligibility_merge_and_sale(self):
        for scroll in (PRAYER, BEAST):
            with self.subTest(scroll=scroll):
                with self.assertRaisesRegex(ValueError, 'Gu Feng'):
                    holder(scroll, champion='DA_Sett19')
                game = Match(7)
                player = game.players[0]
                sett = game.acquire(player, 'DA_Sett19')
                janna = game.acquire(player, 'DA_Janna19')
                game.add_item(player, scroll)
                with self.assertRaises(IllegalAction):
                    game.equip(player, player.items.index(scroll), player.slots.index(sett))
                game.equip(player, player.items.index(scroll), player.slots.index(janna))
                game.acquire(player, 'DA_Janna19')
                merged = game.acquire(player, 'DA_Janna19')
                self.assertEqual(merged.star, 2)
                self.assertEqual(merged.items, [scroll])
                game.sell(player, player.slots.index(merged))
                self.assertEqual(player.items.count(scroll), 1)

    def test_prayer_requires_space(self):
        full = [PRAYER, 'DA_WarmogsArmor', 'DA_Deathblade']
        self.assertEqual(holder(*full).items, full)

    def test_portal_health(self):
        self.assertEqual(holder('DA_ZZRotPortal').hp, holder().hp + 150)

    def test_beast_holder_stats(self):
        base = holder()
        beast = holder(BEAST)
        for stat, bonus in [('ad', base.base_ad * .2), ('ap', 20),
                            ('vamp', .15), ('mana_regen', 3)]:
            self.assertAlmostEqual(beast.stat(stat), base.stat(stat) + bonus)
