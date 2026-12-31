import unittest
from unittest.mock import patch

from env.combat.engine import Combat
from env.combat.trait.da_heavenscale19 import TRAIT_ID
from env.game.bots import BaselinePolicy
from env.game.engine import Match
from env.game.state import CHAMPIONS, IllegalAction


def board(count, levels=(), extras=1):
    names = ['LeeSin', 'Wukong', 'Janna', 'Xayah'][:count] + ['Elise'] * extras
    return [dict(champion=f'DA_{name}19', position=list(divmod(i, 7)), star=2,
                 state={'player_level': levels[i]} if i < len(levels) else {})
            for i, name in enumerate(names)]


class GuFeng(unittest.TestCase):
    def test_pandoras_bench_returns_scroll_from_ineligible_replacement(self):
        game = Match(7)
        p = game.players[0]
        p.level = 8
        scroll = 'DA_Heavenscale19_HeavenlyPrayer'
        unit = game.acquire(p, 'DA_Janna19', items=[scroll])
        game.move_piece(p, p.slots.index(unit), 34)
        p.augment_offers = ['DA_PandorasBench']
        game.select_augment(p, 0)

        def replacement(candidates, weights):
            return [next(cid for cid in candidates if TRAIT_ID not in CHAMPIONS[cid]['traits'])]

        with patch.object(game.rng, 'choices', side_effect=replacement):
            game.round_augments(p)
        self.assertEqual(unit.items, [])
        self.assertEqual(p.items.count(scroll), 1)
        game.move_piece(p, 34, 1)
        game.pool.audit(game)
        Combat([game.combat_board(p), board(0)])

    def offer(self, level=8, auto=False):
        game = Match(7)
        p = game.players[0]
        game.stage, game.round = 5, 1
        p.level, p.hp, p.xp = level, 80, 0
        for slot, name in zip((1, 5, 22, 26), ('Wukong', 'LeeSin', 'Janna', 'Xayah')):
            self.assertFalse(p.choices)
            piece = game.acquire(p, 'DA_' + name + '19')
            if auto and slot == 26:
                game.apply(0, {'type': 'end'})
            else:
                game.move_piece(p, p.slots.index(piece), slot)
        self.assertFalse(p.ready)
        self.assertEqual(game.action_phase(p), 'armory')
        self.assertEqual(len(p.choices), 1)
        self.assertEqual(p.choices[0]['options'], ['DA_Heavenscale19_HeavenlyPrayer',
                                                   'DA_Heavenscale19_DangerousItem'])
        return game, p

    @staticmethod
    def result(game, p, won):
        replay = {'events': [], 'snapshots': [{'units': []}],
                  'team_outcomes': ['win' if won else 'loss']}
        game.apply_outcome(p, replay, 0, {p.index: p.hp}, game.players[1])

    def test_prayer_choice_survives_repositioning_without_repeating(self):
        for auto in (False, True):
            game, p = self.offer(auto=auto)
            game.apply(0, {'type': 'choose_item', 'index': 0})
            self.assertIn('DA_Heavenscale19_HeavenlyPrayer', p.items)
            game.move_piece(p, 1, 28)
            game.move_piece(p, 28, 1)
            self.assertFalse(p.choices)
            self.result(game, p, True)
            self.assertEqual(p.xp, 0)

    def test_bot_pauses_when_a_move_opens_the_scroll_armory(self):
        game = Match(7)
        p = game.players[0]
        p.level, p.gold = 8, 0
        for name in ('Janna', 'Wukong', 'LeeSin', 'Xayah'):
            game.acquire(p, 'DA_' + name + '19')
        policy = BaselinePolicy()
        policy.plan(game, 0)
        self.assertEqual(game.action_phase(p), 'armory')
        game.apply(0, policy.choose(game, 0))
        policy.plan(game, 0)
        self.assertTrue(p.ready)
        self.assertTrue(any('DA_Heavenscale19_HeavenlyPrayer' in u.items for _, u in p.board))

    def test_beast_eliminates_even_with_post_combat_healing(self):
        game, p = self.offer(level=10, auto=True)
        game.apply(0, {'type': 'choose_item', 'index': 1})
        self.assertEqual(p.xp, 16)
        p.max_hp = p.hp = 130
        for name in ('Ekko', 'Kennen', 'Qiyana', 'Senna', 'Yasuo'):
            piece = game.acquire(p, 'DA_' + name + '19')
            game.move_piece(p, p.slots.index(piece), game.free_board_slot(p))
        p.progress['true_damage_side'] = 'B'
        self.result(game, p, False)
        self.assertGreater(p.hp, 100)
        self.result(game, p, False)
        self.assertLessEqual(p.hp, 0)
        self.assertEqual(p.hp, p.history[-1]['hp'])

    def test_beast_remains_after_sale_and_only_consecutive_player_losses_eliminate(self):
        game, p = self.offer()
        game.apply(0, {'type': 'choose_item', 'index': 1})
        self.assertEqual(p.xp, 16)
        game.equip(p, p.items.index('DA_Heavenscale19_DangerousItem'), 22)
        game.sell(p, 22)
        self.result(game, p, False)
        self.result(game, p, True)
        self.assertEqual(p.xp, 20)
        self.result(game, p, False)
        game.after_fight_augments(p, True, False)
        self.assertGreater(p.hp, 0)
        self.result(game, p, False)
        self.assertLessEqual(p.hp, 0)
        self.assertEqual(p.history[-1]['hp'], p.hp)

    def test_beast_level_eleven_five_wins_and_shop(self):
        game, p = self.offer(level=9)
        p.xp = 52
        game.apply(0, {'type': 'choose_item', 'index': 1})
        self.assertEqual((p.level, p.xp), (10, 0))
        for wins in range(1, 6):
            self.result(game, p, True)
            self.assertEqual((p.level, p.xp), (10, 200 * wins) if wins < 5 else (11, 0))
        p.gold = 30
        with self.assertRaises(IllegalAction):
            game.buy_xp(p)
        game.reroll(p)
        self.assertTrue(game.pool.audit(game))
        sim = Combat([game.combat_board(p), board(0)])
        self.assertEqual(sim.units[0].traits_state[TRAIT_ID]['player_level'], 11)

    def test_match_uses_player_level_on_underfilled_board(self):
        game = Match(7)
        player = game.players[0]
        player.level = 8
        for slot, name in enumerate(('Wukong', 'Xayah')):
            unit = game.acquire(player, f'DA_{name}19')
            game.move_piece(player, player.slots.index(unit), slot)
        team = game.combat_board(player)
        sim = Combat([team, board(0)])
        self.assertEqual(len(team), 3)
        self.assertEqual(sim.units[0].traits_state[TRAIT_ID]['player_level'], 8)
        self.assertEqual(sim.units[0].stat('ap'), 116)

    def test_member_bonuses_by_tier_and_side(self):
        for count in (2, 3, 4):
            boards = [board(count, [11] * (count + 1)), board(2, [1])]
            baseline = Combat(boards, traits=False)
            sim = Combat(boards)
            for u, base in zip(sim.units, baseline.units):
                bonus = 0 if u.cid == 'DA_Elise19' else 2 if u.team else 22
                self.assertAlmostEqual(u.stat('ad'), base.stat('ad') + base.base_ad * bonus / 100)
                for key in ('ap', 'armor', 'mr'):
                    self.assertAlmostEqual(u.stat(key), base.stat(key) + bonus)
                hp = base.stat('max_hp') * (1.22 if count >= 3 and bonus == 22 else 1)
                self.assertAlmostEqual(u.stat('max_hp'), hp)
                self.assertAlmostEqual(u.hp, hp)

    def test_nonmember_can_supply_level(self):
        team = board(2)
        team[-1]['state']['player_level'] = 8
        sim = Combat([team, board(0)])
        self.assertEqual(sim.units[0].stat('ap'), 116)
        self.assertEqual(sim.units[0].traits_state[TRAIT_ID]['level_source'], 'explicit')

    def test_standalone_estimate_and_cap(self):
        sim = Combat([board(2), board(2, extras=9)])
        for team, level in enumerate((3, 10)):
            u = sim.living(team)[0]
            self.assertEqual(u.stat('ap'), 100 + level * 2)
            state = u.traits_state[TRAIT_ID]
            self.assertEqual(state['level_source'], 'estimated_from_starting_units')
            self.assertEqual(state['player_level'], level)

    def test_invalid_or_conflicting_levels(self):
        for values in ([0], [12], [True], [1, True], [7.0], [None], [5, 6]):
            with self.subTest(levels=values), self.assertRaisesRegex(ValueError, 'player_level'):
                Combat([board(2, values), board(0)])
