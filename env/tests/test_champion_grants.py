"""Initial and delayed champion grants, counting copies through merges and overflow."""
import unittest
from collections import Counter

from env.game.augments import SUPPORTED
from env.game.engine import Match
from env.game.state import AUGMENTS, CHAMPIONS, RULES


def copies(p):
    counts = Counter()
    for unit in p.units + p.overflow_units:
        counts[unit.cost] += unit.copies
    return counts


class ChampionGrantTests(unittest.TestCase):
    def choose(self, game, cid, stage):
        p = game.players[0]
        game.stage, game.round = RULES['augment_rounds'][stage - 2]
        game.phase = 'augment'
        p.augment_offers = [game.offer_augment(p, int(AUGMENTS[cid]['tier'][-1]), SUPPORTED - {cid})]
        game.apply(0, {'type': 'choose_augment', 'index': 0})
        game.pool.audit(game)

    def test_scheduled_champion_packages(self):
        # Stage, cost, cumulative copy count at each payout relative to selection.
        for cid, stage, cost, payouts in (
            ('DA_ChampDelivery', 2, 2, {0: 3, 6: 6}),
            ('DA_ChampDeliveryPlus', 3, 3, {0: 3, 6: 6}),
            ('DA_ChampDeliveryPlusPlus', 4, 4, {0: 3, 6: 6}),
            ('DA_ThreeFourTime', 2, 3, {0: 0, 4: 1}),
            ('DA_FourFourTime', 3, 4, {0: 0, 4: 1}),
            ('DA_ChampionAirdrop', 2, 2, {0: 3, 5: 6, 11: 10, 18: 15}),
        ):
            with self.subTest(augment=cid):
                game = Match(23)
                p = game.players[0]
                game.combat_index = 3 + (stage - 2) * 6
                initial = copies(p)
                self.choose(game, cid, stage)
                count = payouts[0]
                for age in range(max(payouts) + 2):
                    if age:
                        game.combat_index += 1
                        game.round_augments(p)
                    count = payouts.get(age, count)
                    self.assertEqual(copies(p), initial + Counter({cost: count}), f'round +{age}')
                    game.pool.audit(game)

    def test_missed_connections_respects_player_unlocks(self):
        for unlocked in (False, True):
            with self.subTest(unlocked=unlocked):
                game = Match(23)
                p = game.players[0]
                p.level = 6
                if unlocked:
                    ziggs = game.acquire(p, 'DA_Ziggs19', star=2, items=['DA_Component_BFSword'], grant=True)
                    game.move_piece(p, p.slots.index(ziggs), 0)
                    game.check_unlocks(p, post_combat=True)
                self.assertEqual('DA_Kobuko19' in p.unlocked, unlocked)
                before = {cid: p.count(cid) for cid in CHAMPIONS}
                self.choose(game, 'DA_MissedConnections', 3)
                for cid, row in CHAMPIONS.items():
                    eligible = row['cost'] == 1 and (cid != 'DA_Kobuko19' or unlocked)
                    self.assertEqual(p.count(cid) - before[cid], int(eligible), cid)

    def test_future_focused_requires_five_player_combats(self):
        game = Match(23)
        p = game.players[0]
        initial, gold = copies(p), p.gold
        self.choose(game, 'DA_FutureFocused', 2)
        self.assertEqual(p.hp, 80)
        game.after_fight_augments(p, True, False)
        for n in range(1, 7):
            p.rounds_fought += 1
            game.after_fight_augments(p, n % 2 == 0, True, game.players[1])
            self.assertEqual(copies(p), initial + Counter({4: 3 if n >= 5 else 0}))
            self.assertEqual(p.gold - gold, 5 if n >= 5 else 0)
            game.pool.audit(game)
