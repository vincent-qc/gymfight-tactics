"""Ionic Spark performance loot, targeting, and effects on real combat units."""
import unittest
from copy import deepcopy

from env.combat.engine import Combat
from env.game.engine import Match
from env.game.gym import TFTEnv
from env.game.state import IllegalAction

PREFIX = 'DA_IonicSpark19_'
GIFTS = {
    'SmallAD': ('ad', .15), 'SmallAP': ('ap', 15), 'SmallAS': ('as', .12),
    'SmallCrit': ('crit', .10), 'SmallHP': ('max_hp', .15),
    'LargeAP': ('ap', 50), 'LargeAS': ('as', .50),
    'LargeCrit': ('crit', .50), 'LargeHP': ('max_hp', .50),
}


class IonicConsumables(unittest.TestCase):
    def give(self, game, suffix, slot):
        p = game.players[0]
        game.add_item(p, PREFIX + suffix)
        action = dict(type='equip', item=p.items.index(PREFIX + suffix), slot=slot)
        before = p.items.copy()
        with self.assertRaises(IllegalAction):
            game.apply(0, dict(action, slot=3))  # Non-Ionic Ziggs
        self.assertEqual(p.items, before)
        equipped = p.slots[slot].items.copy()
        game.apply(0, action)
        self.assertNotIn(PREFIX + suffix, p.items)
        self.assertEqual(p.slots[slot].items, equipped)

    def test_native_and_emblem_holders_against_unboosted_mirrors(self):
        for gift, (stat, amount) in GIFTS.items():
            for cid, count in [('DA_Lux19', 1), ('DA_Taric19', 2)]:
                with self.subTest(gift=gift, champion=cid):
                    game = Match(1)
                    p = game.players[0]
                    p.level = 3
                    gear = ('DA_BrambleVest', 'DA_DragonsClaw') if count == 2 else ()
                    unit = game.acquire(p, cid, star=count, items=gear)
                    if count == 2:
                        game.add_item(p, PREFIX + 'Emblem')
                        game.apply(0, dict(type='equip', item=p.items.index(PREFIX + 'Emblem'), slot=28))
                        self.assertEqual(len(unit.items), 3)
                    game.move_piece(p, 28, 0)
                    control = deepcopy(game.combat_board(p))
                    for _ in range(count):
                        self.give(game, gift + 'Consumable', 0)
                    sim = Combat([game.combat_board(p), control], traits=False)
                    holder, mirror = [u for u in sim.units if u.cid == unit.champion]
                    base = {'ad': mirror.base_ad, 'as': mirror.base_as, 'max_hp': mirror.base_hp}
                    for key in ('ad', 'ap', 'as', 'max_hp', 'crit'):
                        delta = amount * count * base.get(key, 1) if key == stat else 0
                        self.assertAlmostEqual(holder.stat(key) - mirror.stat(key), delta, msg=key)
                    self.assertEqual(holder.hp, holder.stat('max_hp'))

    def test_encores_copy_one_star_and_respect_cost_in_gym(self):
        for kind in ('LesserEncore', 'GreaterEncore'):
            with self.subTest(kind=kind):
                env = TFTEnv()
                env.reset(seed=1)
                game = env.game
                p = game.players[0]
                low = game.acquire(p, 'DA_Briar19', star=2)
                high = game.acquire(p, 'DA_Aurora19', star=2)
                game.add_item(p, PREFIX + kind)
                action = dict(type='equip', item=p.items.index(PREFIX + kind), slot=29)
                mask = env.action_masks()
                for slot, valid in ((0, False), (3, False), (28, True), (29, kind == 'GreaterEncore')):
                    self.assertEqual(mask[env.action_id(dict(action, slot=slot))], valid)
                if kind == 'LesserEncore':
                    with self.assertRaises(IllegalAction):
                        game.apply(0, action)
                    action['slot'] = 28
                holder = p.slots[action['slot']]
                game.apply(0, action)
                self.assertNotIn(PREFIX + kind, p.items)
                self.assertEqual((low.items, high.items), ([], []))
                self.assertEqual((p.slots[30].champion, p.slots[30].star), (holder.champion, 1))

    def test_full_bench_requires_an_immediate_merge(self):
        for kind in ('LesserEncore', 'GreaterEncore'):
            with self.subTest(kind=kind):
                game = Match(1)
                p = game.players[0]
                for name in ('Lux', 'Annie', 'Aurora', 'Briar', 'Elise', 'Gwen', 'Jinx', 'Taric', 'Sett'):
                    game.acquire(p, 'DA_' + name + '19')
                game.add_item(p, PREFIX + kind)
                action = dict(type='equip', item=p.items.index(PREFIX + kind), slot=28)
                with self.assertRaises(IllegalAction):
                    game.apply(0, action)
                self.assertIn(PREFIX + kind, p.items)
                game.move_piece(p, 28, 3)
                game.sell(p, 28)
                game.acquire(p, 'DA_Lux19')
                game.apply(0, dict(action, slot=3))
                self.assertEqual([u.star for u in p.units if u.champion == 'DA_Lux19'], [2])
                self.assertFalse(p.overflow_units)

    def test_second_qualifying_pvp_performance_awards_a_consumable(self):
        game = Match(1)
        p = game.players[0]
        p.level = 8
        p.items.clear()
        game.stage = 4
        replay = dict(team_outcomes=['win', 'loss'], events=[], snapshots=[dict(units=[])])
        for i, name in enumerate(('Annie', 'Aurora', 'Briar', 'Elise', 'Gwen', 'Jinx', 'Lux')):
            game.acquire(p, 'DA_' + name + '19')
            game.move_piece(p, 28, i + 7)
            if i >= 5:
                game.apply_outcome(p, replay, 0, {0: p.hp}, game.players[1])
                self.assertEqual(p.items, [])
        game.consume_combat(p, replay, 0, pvp=False)
        self.assertEqual(p.progress['ionic_performances'], 1)
        game.apply_outcome(p, replay, 0, {0: p.hp}, game.players[1])
        self.assertEqual(len(p.items), 1)
        self.assertIn(p.items[0], {PREFIX + gift + 'Consumable' for gift in GIFTS}
                      | {PREFIX + 'LesserEncore', PREFIX + 'GreaterEncore'})
