"""Game history must follow the copy that receives the hero transformation."""
import unittest

from env.combat.engine import Combat
from env.game.engine import Match
from env.game.state import Piece, Player


class HeroHistoryTests(unittest.TestCase):
    def test_duplicate_kennen_history_follows_transformed_actor(self):
        game = Match(7)
        augment = 'DA_Kennen19_HeroAugment'
        for side in (0, 1):
            for star, items in [(2, []), (1, ['DA_Component_GiantsBelt']), (1, [])]:
                with self.subTest(side=side, star=star, items=items):
                    p = Player(side, augments=[augment], augment_state={augment: {}})
                    p.slots[0] = Piece('z', 'DA_Kennen19', kills=2)
                    p.slots[9] = Piece('a', 'DA_Kennen19', star=star, items=items, kills=7)
                    p.slots[28] = Piece('bench', 'DA_Kennen19', star=3, kills=40)
                    boards = [[], []]
                    boards[side] = game.combat_board(p)
                    boards[1-side] = [{'champion': 'DA_Taric19', 'position': [0, 0]}]
                    augments = [[], []]
                    augments[side] = game.combat_augments(p, side)
                    sim = Combat(boards, augments=augments, traits=False)
                    first, second = sim.living(side)
                    self.assertNotIn('augment_hero', first.kernel_state)
                    self.assertEqual(second.kernel_state['augment_hero']['permanent_true_damage'], 14)

    def test_benched_kennen_supplies_no_history(self):
        augment = 'DA_Kennen19_HeroAugment'
        p = Player(0, augments=[augment], augment_state={augment: {}})
        p.slots[28] = Piece('bench', 'DA_Kennen19', kills=40)
        self.assertNotIn('kills_before', Match(7).combat_augments(p, 0)[0]['state'])
