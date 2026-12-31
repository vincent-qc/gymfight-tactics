"""Round income through augment selection, settlement and combat setup."""
import unittest

from env.combat.engine import Combat
from env.game.engine import Match


class Interest(unittest.TestCase):
    def select(self, cid, grant, stage=2):
        game = Match(7)
        p = game.players[0]
        game.stage, game.round = stage, 1 if stage == 2 else 2
        game.phase = 'augment'
        p.gold = 0
        p.augment_offers = [cid]
        game.apply(0, {'type': 'choose_augment', 'index': 0})
        self.assertEqual((p.gold, p.free_rerolls), (grant, 0))
        return game, p

    def test_interest_before_income_and_no_carousel_payout(self):
        game, p = self.select('DA_HedgeFund', 22)
        game.round = 2
        p.gold, p.streak = 99, 5
        game.start_round()
        self.assertEqual((p.gold, p.progress['interest_earned']), (115, 9))
        game.round = 3
        game.start_round()
        self.assertEqual((p.gold, p.progress['interest_earned']), (132, 19))
        game.round = 4
        game.start_round()
        self.assertEqual((p.gold, p.progress['interest_earned']), (132, 19))

    def test_interest_disabled(self):
        for cid, grant, bonus in [('DA_Hustler', 3, 3), ('DA_GoingLong', 10, 0)]:
            with self.subTest(cid=cid):
                game, p = self.select(cid, grant)
                p.gold = 80
                game.round = 2
                game.start_round()
                self.assertEqual((p.gold, p.progress['interest_earned']), (85 + bonus, 0))

    def test_capital_gains_pays_once_including_3_3_interest(self):
        for cid, grant, payout in [('DA_CapitalGainsI', 1, 8), ('DA_CapitalGainsII', 3, 10)]:
            with self.subTest(cid=cid):
                game, p = self.select(cid, grant)
                state = p.augment_state[cid]
                p.gold = 30
                game.stage, game.round = 3, 2
                game.start_round()
                self.assertEqual((p.gold, state['stored_interest']), (38, 3))
                p.gold = 60
                game.round = 3
                game.start_round()
                self.assertEqual((p.gold, state['stored_interest']), (70 + payout, 8))
                game.round = 5
                game.start_round()
                self.assertEqual((p.gold, state['stored_interest']), (80 + payout, 8))

    def test_strategy_health_follows_owned_pieces_into_combat(self):
        for cid, grant, cap, hp in [('DA_InvestmentStrategyI', 3, 5, 8),
                                    ('DA_InvestmentStrategy', 6, 7, 10)]:
            with self.subTest(cid=cid):
                game, p = self.select(cid, grant)
                game.round = 2
                p.gold = 90
                game.start_round()
                self.assertEqual(p.gold, 95 + cap)
                new = game.acquire(p, 'DA_Ashe19')
                p.gold = 10
                game.round = 3
                game.start_round()
                game.move_piece(p, p.slots.index(new), 27)
                boards = [game.combat_board(game.players[1]), game.combat_board(p)]
                base = Combat(boards, traits=False)
                boosted = Combat(boards, traits=False, augments=[[], game.combat_augments(p, 1)])
                self.assertEqual([b.stat('max_hp') - a.stat('max_hp') for a, b in zip(base.units, boosted.units)],
                                 [0, (cap + 1) * hp, hp])

    def test_invested_rerolls_use_post_income_balance_and_stack(self):
        for cid, grant, stage in [('DA_InvestedPlus', 26, 3), ('DA_InvestedPlusPlus', 45, 4)]:
            with self.subTest(cid=cid):
                game, p = self.select(cid, grant, stage)
                for rnd, gold, total in [(3, 49, 0), (4, 90, 0), (5, 50, 1), (6, 60, 3), (7, 90, 6)]:
                    game.round, p.gold = rnd, gold
                    game.start_round()
                    self.assertEqual(p.free_rerolls, total)
