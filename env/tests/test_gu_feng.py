import unittest

from env.combat.engine import Combat
from env.combat.trait.da_heavenscale19 import TRAIT_ID
from env.game.engine import Match


def board(count, levels=(), extras=1):
    names = ['LeeSin', 'Wukong', 'Janna', 'Xayah'][:count] + ['Elise'] * extras
    return [dict(champion=f'DA_{name}19', position=list(divmod(i, 7)), star=2,
                 state={'player_level': levels[i]} if i < len(levels) else {})
            for i, name in enumerate(names)]


class GuFeng(unittest.TestCase):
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
