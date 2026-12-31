"""19.2 Tactician items roll for one gold at distinct combat boundaries."""
import unittest
from unittest.mock import patch

from env.combat.engine import Combat
from env.combat import items
from env.game.engine import Match
from env.game.state import COMPLETED, RADIANT, IllegalAction
from env.tests.test_combat import spec


class TacticianItems(unittest.TestCase):
    def test_pan_and_spatula_augments_include_all_three_recipes(self):
        for item in ('DA_TacticiansCrown', 'DA_TacticiansShield', 'DA_TacticiansCape'):
            with self.subTest(item=item):
                game = Match(7)
                p = game.players[0]
                p.level = 3
                p.augment_offers = ['DA_CookingPot']
                game.select_augment(p, 0)
                holder = game.acquire(p, 'DA_Taric19', items=[item])
                game.move_piece(p, p.slots.index(holder), 2)
                game.round_augments(p)
                self.assertEqual(game.team_cap(p), 4)
                bonus = game.combat_augments(p, 0)[0]['state']
                self.assertEqual(bonus['permanent_health_by_unit'], {'0:0': 0, '0:1': 70})
                sim = Combat([game.combat_board(p), [spec()]], augments=[['DA_URF'], []], traits=False)
                unit, ally, _ = sim.units
                self.assertAlmostEqual(unit.stat('as'), 1.2 * unit.base_as)
                self.assertEqual(unit.stat('mana_regen'), 3)
                self.assertEqual(ally.stat('mana_regen'), 0)

    def test_ordinary_gear_pools_exclude_team_size_items_and_chests(self):
        game = Match(23)
        p = game.players[0]
        self.assertEqual((len(COMPLETED), len(RADIANT)), (36, 36))
        self.assertFalse(set(items.TACTICIANS) & set(COMPLETED))
        self.assertNotIn('DA_RadiantLuckyItemChest', RADIANT)
        self.assertFalse(game.can_equip(p.board[0][1], 'DA_RadiantLuckyItemChest'))
        for kind, pool in [('radiant', RADIANT), ('completed', COMPLETED)]:
            self.assertEqual(set(items.GENERATED_POOLS[kind]), {i for i in pool if 'ThiefsGloves' not in i})
        p.board[0][1].items = ['DA_TacticiansShield']
        p.consumables['masterwork'] = 1
        with self.assertRaises(IllegalAction):
            game.use_consumable(p, 'masterwork', p.board[0][0])
        self.assertEqual(p.consumables['masterwork'], 1)

    def fight(self, item, roll, expected, *, dies=False, win=True):
        game = Match(7)
        p = game.players[0]
        p.level = 4
        piece = game.acquire(p, 'DA_Taric19', items=['DA_Tacticians' + item])
        game.move_piece(p, p.slots.index(piece), 1)
        sim = Combat([game.combat_board(p), [spec()]], traits=False)
        holder, ally, enemy = sim.units
        for unit in sim.units:
            unit.next_action = sim.max_time
        if dies:
            sim.later(.25, lambda: sim.execute(enemy, holder))
        if win:
            sim.later(20.25 if item == 'Cape' else .5, lambda: sim.execute(ally, enemy))
        else:
            sim.later(.5, lambda: sim.execute(enemy, ally))
        with patch.object(sim.rng, 'random', return_value=roll):
            if item == 'Cape':
                for _ in range(round(9.95 / sim.dt)):
                    sim.step()
                self.assertEqual(holder.items_state.get('gold_estimate', 0), 0)
                sim.step()
                self.assertEqual(holder.items_state.get('gold_estimate', 0), expected)
            replay = sim.run()
        self.assertEqual(replay['winner'], 0 if win else 1)
        # Re-reading a finished victory cannot pay again or retry a failed roll.
        if item == 'Crown' and win:
            with patch.object(sim.rng, 'random', return_value=0):
                replay = sim.run()
        grants = [e['amount'] for e in replay['events'] if e['kind'] == 'item_gold']
        self.assertEqual(grants, [1] * expected)
        self.assertEqual(holder.items_state.get('gold_estimate', 0), expected)
        before = p.gold
        game.consume_combat(p, replay, 0)
        self.assertEqual(p.gold - before, expected)

    def test_cape_rolls_once_at_ten_seconds_if_alive(self):
        self.fight('Cape', .099, 1)
        self.fight('Cape', .10, 0)
        self.fight('Cape', .099, 0, dies=True)

    def test_shield_rolls_on_death_only(self):
        self.fight('Shield', .099, 1, dies=True, win=False)
        self.fight('Shield', .10, 0, dies=True)
        self.fight('Shield', .099, 0)

    def test_crown_rolls_on_team_victory_even_if_holder_died(self):
        self.fight('Crown', .099, 1)
        self.fight('Crown', .099, 1, dies=True)
        self.fight('Crown', .10, 0)
        self.fight('Crown', .099, 0, dies=True, win=False)

    def test_crown_copies_roll_independently_on_the_winning_side(self):
        sim = Combat([[spec(items=['DA_TacticiansCrown'])],
                      [spec(items=['DA_TacticiansCrown'] * 2)]], traits=False)
        loser, winner = sim.units
        sim.execute(winner, loser)
        with patch.object(sim.rng, 'random', side_effect=[.9, .01]) as roll:
            replay = sim.run()
        self.assertEqual(roll.call_count, 2)
        self.assertEqual([e['source'] for e in replay['events'] if e['kind'] == 'item_gold'], [winner.uid])
        self.assertEqual(len(replay['snapshots']), 1)
        self.assertEqual(replay['snapshots'][0]['units'][1]['mechanics']['items']['gold_estimate'], 1)
