"""Early and mid-game economy picks carried together from 3-2 through 3-7."""
import unittest
from itertools import product

from env.game.augments import SUPPORTED
from env.game.engine import Match
from env.game.state import AUGMENTS, RULES


# Immediate gold, XP and shop rerolls from the pinned descriptions.
EARLY = {
    'Hustler': (3, 0, 0), 'QuickStreaks': (2, 0, 0),
    'CalculatedLoss': (0, 0, 0), 'KeepingTempo': (0, 0, 0),
    'UpwardMobility': (0, 0, 0), 'GoingLong': (10, 0, 0),
    'LevelUp': (0, 8, 0), 'HedgeFund': (22, 0, 0),
    'PatientStudy': (0, 0, 0), 'LateGameScaling': (0, 0, 0),
    'PatienceIsAVirtue': (0, 0, 5), 'CapitalGainsI': (1, 0, 0),
    'InvestmentStrategy': (6, 0, 0),
}
MID = {
    'Kingslayer': (1, 0, 0), 'TradeSectorPlus': (8, 0, 0),
    'InvestedPlus': (26, 0, 0), 'EpochPlus': (0, 8, 3),
    'EpicRolldown': (0, 0, 0), 'ExplosiveGrowth': (0, 7, 0),
    'CognitiveTaxPlus': (12, 3, 0),
}


class EconomyPairs(unittest.TestCase):
    def pick(self, game, p, name, grant):
        cid = 'DA_' + name
        tier = int(AUGMENTS[cid]['tier'][-1])
        game.phase = 'augment'
        p.augment_offers = [game.offer_augment(p, tier, SUPPORTED - {cid})]
        gold, xp, rolls = p.gold, p.xp, p.free_rerolls
        game.apply(0, {'type': 'choose_augment', 'index': 0})
        self.assertEqual((p.gold - gold, p.xp - xp, p.free_rerolls - rolls), grant)
        return cid

    def play_pair(self, early, mid):
        game = Match(34)
        p, opponent = game.players[:2]
        game.stage, game.round = RULES['augment_rounds'][0]
        p.level, p.xp = 4, 0
        first = self.pick(game, p, early, EARLY[early])

        # Resume just before the second pick, with 12 XP left to level eight.
        game.stage, game.round = RULES['augment_rounds'][1]
        game.combat_index, p.rounds_fought = 10, 6
        p.level, p.xp, p.hp, p.gold = 7, RULES['xp_to_next']['7'] - 12, 71, 30 if mid == 'InvestedPlus' else 86
        if early == 'CapitalGainsI':
            p.augment_state[first]['stored_interest'] = 19
        unit = game.acquire(p, 'DA_Olaf19')
        second = self.pick(game, p, mid, MID[mid])
        self.assertEqual(p.augments, [first, second])

        price, step = (3 if early == 'UpwardMobility' else 4), (6 if early == 'LevelUp' else 4)
        remaining = 12 - MID[mid][1]
        buys = (remaining + step - 1) // step
        gold, rolls = p.gold - price * buys, p.free_rerolls
        for _ in range(buys):
            game.apply(0, {'type': 'buy_xp'})
        xp = buys * step - remaining
        rolls += 2 * (early == 'UpwardMobility') + 20 * (mid == 'EpicRolldown')
        self.assertEqual((p.level, p.xp, p.hp, p.gold, p.free_rerolls),
                         (8, xp, 73 if early == 'UpwardMobility' else 71, gold, rolls))

        replay = {'team_outcomes': ['win', 'loss'], 'snapshots': [
            {'units': [{'id': '0:0', 'alive': True, 'team': 0}]}]}
        cap = {'GoingLong': 0, 'Hustler': 0, 'InvestmentStrategy': 7, 'HedgeFund': 10}.get(early, 5)
        total = 0
        for turn, (rnd, streak) in enumerate(((3, 1), (5, -1), (6, -2), (7, 1))):
            opponent.hp = 95 if turn == 0 else 20
            won = streak > 0
            game.apply_outcome(p, replay, int(not won), {q.index: q.hp for q in game.players}, opponent)
            game.combat_index += 1
            gold += int(won)
            if mid == 'Kingslayer' and won:
                gold += 6 if turn == 0 else 1
            if not won and early == 'CalculatedLoss':
                gold += 2
                rolls += 1
            if won and early == 'KeepingTempo':
                rolls += 1
            xp += {'GoingLong': 4, 'PatientStudy': 2 if won else 3}.get(early, 0)
            self.assertEqual(p.streak, streak * (2 if early == 'QuickStreaks' else 1))
            self.assertEqual((p.gold, p.xp, p.free_rerolls), (gold, xp, rolls))
            game.advance_round()
            if rnd == 5:
                self.assertEqual(game.phase, 'carousel')
                self.assertEqual((p.gold, p.xp, p.free_rerolls), (gold, xp, rolls))
                while game.carousel_order:
                    index = next(i for i, choice in enumerate(game.carousel) if choice)
                    game.apply(game.carousel_order[0], {'type': 'choose_carousel', 'index': index})
            self.assertEqual((game.stage, game.round), (3, rnd))
            interest = min(cap, gold // 10)
            total += interest
            gold += 5 + interest + int(abs(p.streak) >= 2)
            if early == 'CapitalGainsI' and rnd == 3:
                gold += 19 + interest
            if early == 'Hustler' and rnd != 7:
                gold += 3
            xp += 2
            if early == 'LateGameScaling' and rnd != 7:
                xp += 2
            if mid == 'ExplosiveGrowth' and turn < 3:
                xp += 7
            rolls += int(early == 'PatienceIsAVirtue') + int(mid == 'TradeSectorPlus')
            if mid == 'InvestedPlus':
                rolls += sum(gold >= threshold for threshold in (60, 70, 80))
            self.assertEqual((p.gold, p.xp, p.free_rerolls), (gold, xp, rolls), rnd)
            self.assertEqual(p.progress['interest_earned'], total)
            if early == 'InvestmentStrategy':
                self.assertEqual(p.augment_state[first]['interest_by_unit'][unit.uid], total)
        for _ in range(rolls):
            game.apply(0, {'type': 'reroll'})
        self.assertEqual((p.gold, p.free_rerolls), (gold, 0))
        game.apply(0, {'type': 'reroll'})
        self.assertEqual(p.gold, gold - 2)
        game.pool.audit(game)


for first, second in product(EARLY, MID):
    setattr(EconomyPairs, f'test_{first}_with_{second}',
            lambda self, a=first, b=second: self.play_pair(a, b))
