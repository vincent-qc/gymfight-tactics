import unittest
from unittest.mock import patch

from env.game.engine import Match
from env.game.followers import grant_follower
from env.game.state import CHAMPIONS


class Followers(unittest.TestCase):
    def setUp(self):
        self.g = Match(7)
        self.p = self.g.players[0]
        self.board = self.p.board[0][1].champion
        self.g.stage, self.g.round = 3, 2

    def gift(self, roll=0):
        with patch.object(self.g.rng, 'random', return_value=roll):
            cid = grant_follower(self.g, self.p)
        self.g.pool.audit(self.g)
        return cid

    def test_first_tailored_round(self):
        self.g.round = 1
        cid = self.gift()
        self.assertNotEqual(cid, self.board)
        self.assertEqual(CHAMPIONS[cid]['cost'], 1)
        self.assertEqual(self.p.progress['seraphine_bank'], 0)
        self.g.round = 2
        self.assertEqual(self.gift(.499), self.board)
        self.assertEqual(self.p.progress['seraphine_bank'], 0)

    def test_board_then_bench_and_cooldown(self):
        self.g.acquire(self.p, 'DA_Annie19')
        self.p.progress['seraphine_bank'] = 4
        self.assertEqual(self.gift(), self.board)
        self.assertEqual(self.gift(), 'DA_Annie19')
        self.assertEqual(self.p.progress['seraphine_bank'], 2.5)
        self.assertNotEqual(self.gift(), self.board)
        self.assertNotEqual(self.gift(), self.board)
        self.assertEqual(self.gift(), self.board)
        self.assertEqual(self.p.board[0][1].star, 2)

    def test_copy_limits_count_upgraded_units(self):
        for _ in range(2):
            self.g.acquire(self.p, self.board, star=2)
            self.g.acquire(self.p, 'DA_Garen19')
        self.p.progress['seraphine_bank'] = 9
        self.assertNotIn(self.gift(), (self.board, 'DA_Garen19'))
        self.assertFalse(self.g.events[-1]['tailored'])

    def test_stage_chances_and_deposits(self):
        for stage, chance, deposit in ((3, .5, 1.5), (4, .6, 1.5), (5, .75, 2), (6, .75, 2.5)):
            with self.subTest(stage=stage):
                g = Match(7)
                p = g.players[0]
                g.stage, g.round = stage, 2
                with patch.object(g.rng, 'random', side_effect=[chance, chance - .001]):
                    grant_follower(g, p)
                    self.assertFalse(g.events[-1]['tailored'])
                    grant_follower(g, p)
                    self.assertTrue(g.events[-1]['tailored'])
                self.assertEqual(p.progress['seraphine_bank'], 2 * deposit - 2.5)
                g.pool.audit(g)

    def test_random_thresholds_and_actual_spend(self):
        self.g.stage = 6
        self.p.progress['seraphine_bank'] = 5
        def highest(choices):
            self.assertNotIn(self.board, choices)
            self.assertFalse(set(choices) & self.g.unlocks.keys())
            return max(choices, key=lambda cid: CHAMPIONS[cid]['cost'])
        with patch.object(self.g.rng, 'choice', side_effect=highest):
            self.assertEqual(CHAMPIONS[self.gift(.75)]['cost'], 3)
        self.assertEqual(self.p.progress['seraphine_bank'], 4.5)

    def test_empty_pool_preserves_credit_and_history(self):
        self.g.stage = 4
        self.p.progress['seraphine_recent'] = [self.board]
        for cid, n in self.g.pool.available.items():
            if CHAMPIONS[cid]['cost'] == 1:
                self.g.pool.take(cid, n)
                self.g.players[1].choices.append({'reserved': {cid: n}})
        self.assertIsNone(self.gift(.6))
        self.assertEqual(self.p.progress['seraphine_recent'], [self.board])
        self.assertEqual(self.p.progress['seraphine_bank'], 1.5)
