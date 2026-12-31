"""Interactions between early and mid-game offers on the same player."""
import unittest

from env.game.augments import SUPPORTED
from env.game.engine import Match
from env.game.state import AUGMENTS, RULES


class OfferCombinations(unittest.TestCase):
    def pair(self, early, mid):
        game = Match(17)
        p = game.players[0]
        for cid, (stage, rnd) in zip((early, mid), RULES['augment_rounds']):
            game.stage, game.round = stage, rnd
            p.level = stage * 2
            game.phase = 'augment'
            tier = int(AUGMENTS[cid]['tier'][-1])
            p.augment_offers = [game.offer_augment(p, tier, SUPPORTED - {cid})]
            game.apply(0, {'type': 'choose_augment', 'index': 0})
        self.assertEqual(p.augments, [early, mid])
        return game, p

    def fight(self, game, won):
        replay = {'team_outcomes': ['win', 'loss'], 'snapshots': [
            {'units': [{'id': '0:0', 'alive': True, 'team': 0}]}]}
        game.apply_outcome(game.players[0], replay, int(not won),
                           {p.index: p.hp for p in game.players}, game.players[1])
        game.combat_index += 1

    def test_level_eight_stacks_both_grants_once(self):
        game, p = self.pair('DA_UpwardMobility', 'DA_EpicRolldown')
        p.level, p.xp = 7, RULES['xp_to_next']['7'] - 8
        p.hp, p.gold = 79, 11
        for expected in [(7, 79, 8, 0), (8, 81, 5, 22), (8, 81, 2, 22)]:
            game.apply(0, {'type': 'buy_xp'})
            self.assertEqual((p.level, p.hp, p.gold, p.free_rerolls), expected)
        for _ in range(22):
            game.apply(0, {'type': 'reroll'})
        self.assertEqual((p.gold, p.free_rerolls), (2, 0))
        game.apply(0, {'type': 'reroll'})
        self.assertEqual(p.gold, 0)
        game.pool.audit(game)

    def test_crafting_pays_rerolls_but_slammin_requires_equipping(self):
        game, p = self.pair('DA_CraftedCrafting', 'DA_SlamminPlus')
        unit = game.acquire(p, 'DA_Olaf19')
        game.move_piece(p, p.slots.index(unit), 0)
        game.add_item(p, 'DA_Component_ChainVest')  # Combine with the starting component.
        game.apply(0, {'type': 'combine', 'a': 0, 'b': 1})
        self.assertEqual((len(p.items), p.free_rerolls), (1, 2))
        xp = p.xp
        self.fight(game, True)
        self.assertEqual(p.xp, xp)
        game.advance_round()
        game.apply(0, {'type': 'equip', 'item': 0, 'slot': 0})
        self.fight(game, False)
        self.assertEqual((p.xp, p.free_rerolls), (xp + 4, 2))
        game.pool.audit(game)

    def test_streak_and_shop_rewards_skip_carousel(self):
        game, p = self.pair('DA_QuickStreaks', 'DA_TradeSectorPlus')
        p.gold, p.streak = 50, 4
        self.fight(game, True)
        game.advance_round()
        # Win gold, base income, capped interest and a six-win streak.
        self.assertEqual((p.gold, p.streak, p.free_rerolls), (64, 6, 1))
        self.fight(game, False)
        game.advance_round()
        self.assertEqual(game.phase, 'carousel')
        self.assertEqual((p.gold, p.streak, p.free_rerolls), (64, -2, 1))
        while game.carousel_order:
            index = next(i for i, choice in enumerate(game.carousel) if choice)
            game.apply(game.carousel_order[0], {'type': 'choose_carousel', 'index': index})
        self.assertEqual((p.gold, p.streak, p.free_rerolls), (75, -2, 2))
        game.pool.audit(game)
