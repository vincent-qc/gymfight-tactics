"""Stats on Stats consumables from planning actions through repeated combats."""
import unittest

from env.combat.engine import Combat
from env.game.engine import Match
from env.game.research_rules import FACTS
from env.game.state import IllegalAction


class StatBoosters(unittest.TestCase):
    def check_stats(self, sim, kind, count):
        holder, control = sim.units
        self.assertEqual(holder.cid, control.cid)
        # Sett gains 30% more max health from all sources.
        expected = {
            'stat_hp': {'max_hp': 130 if holder.cid == 'DA_Sett19' else 100},
            'stat_ad': {'ad': control.base_ad * .08},
            'stat_ap': {'ap': 8},
            'stat_as': {'as': control.base_as * .08},
            'stat_armor': {'armor': 10, 'mr': 10},
            'stat_regen': {'mana_regen': 1},
        }
        for stat in ('max_hp', 'ad', 'ap', 'as', 'armor', 'mr', 'mana_regen'):
            self.assertAlmostEqual(holder.stat(stat) - control.stat(stat),
                                   count * expected[kind].get(stat, 0), msg=stat)
        self.assertEqual(holder.hp, holder.stat('max_hp'))
        if kind == 'stat_regen':
            sim.step()
            self.assertAlmostEqual(holder.mana - control.mana, count * sim.dt)

    def test_single_board_and_stacked_bench_grants_survive_death(self):
        self.assertCountEqual(FACTS['stat_boosters'], (
            'stat_hp', 'stat_ad', 'stat_ap', 'stat_as', 'stat_armor', 'stat_regen'))
        for kind in FACTS['stat_boosters']:
            for count in (1, 2):
                with self.subTest(kind=kind, count=count):
                    game = Match(1)  # Ziggs starts on the board.
                    player = game.players[0]
                    slot = 3
                    if count == 2:
                        piece = game.acquire(player, 'DA_Sett19', star=2)
                        slot = player.slots.index(piece)
                    player.augment_state['DA_StatsOnStats'] = {'booster_pool': {kind: count}}
                    game.sourced_stat_boosters(player, count)
                    action = dict(type='consumable', consumable=kind, slot=slot)
                    with self.assertRaises(IllegalAction):
                        game.apply(0, dict(action, slot=0))
                    self.assertEqual(player.consumables[kind], count)
                    for _ in range(count):
                        game.apply(0, action)
                    self.assertEqual(player.consumables[kind], 0)
                    with self.assertRaises(IllegalAction):
                        game.apply(0, action)
                    if slot != 3:
                        game.move_piece(player, slot, 3)
                    piece = player.slots[3]
                    self.assertFalse(piece.items)
                    plain = [dict(champion=piece.champion, star=piece.star, position=[0, 3])]
                    sim = Combat([game.combat_board(player), plain], traits=False)
                    self.check_stats(sim, kind, count)
                    sim.execute(sim.units[1], sim.units[0])
                    self.assertFalse(sim.units[0].alive)
                    game.consume_combat(player, sim.run(), 0)
                    again = Combat([game.combat_board(player), plain], traits=False)
                    self.check_stats(again, kind, count)
