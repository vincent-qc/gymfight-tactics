"""Per-offer rejection, income after a loss, and comeback regressions."""
from copy import deepcopy
import unittest

from env.combat.augments import COMBAT_IDS
from env.game.augments import SUPPORTED
from env.game.engine import Match
from env.game.state import AUGMENTS, CHAMPIONS, IllegalAction, RULES
from env.tests.test_offer_coverage import NO_ROUND


ELIGIBLE = SUPPORTED - set(COMBAT_IDS) - NO_ROUND

# Fixed gold grants from the pinned descriptions, before opening any armory.
GOLD = {
    '19_HeartsteelPrismaticTour': 7, '19_HeartsteelPrismaticTourPlus': 2,
    '19_IonicSparkPrismaticTour': 7, '19_IonicSparkPrismaticTourPlus': 10,
    '19_KDAPrismaticTour': 10, '19_KDAPrismaticTourPlus': 0,
    '19_PentakillPrismaticTour': 7, '19_PentakillPrismaticTourPlus': 6,
    '19_TrueDamagePrismaticTour': 2,
    'AdvancedLoan': 24, 'AdvancedLoanPlus': 33, 'AllThatShimmers+': 4,
    'BigGrabBag': 2, 'BuildABud': 9, 'CalledShot': 4, 'CognitiveOverload': 11,
    'CognitiveTax': 8, 'CognitiveTaxPlus': 12, 'ComponentQuest': 1,
    'ConstructACompanion': 2, 'ExclusiveCustomization': 7, 'ForgeAFriend': 5,
    'FourFourTime': 4, 'GainGold': 21, 'GainGoldPlus': 28, 'GoingLong': 10,
    'GoldenGamble': 2, 'GoldenGamblePlus': 3, 'GoldenGamblePlusPlus': 6,
    'GoodFOURtune': 16, 'Heavenscale19_TheImmortalJourney': 10, 'HedgeFund': 22,
    'HeroicGrabBag': 6, 'HeroicGrabBagPlus': 8, 'HeroicGrabBagPlusPlus': 14,
    'InvestedPlus': 26, 'InvestedPlusPlus': 45, 'IronAssets': 3, 'KickStart': 1,
    'Kingslayer': 1, 'MaliciousMonetization': 6, 'Min_Max': 4, 'MoneyHungryPlus': 13,
    'MoneyHungry_NotBroken': 7, 'MoneyMonsoon': 7, 'OneTwoFive': 2,
    'PandorasBench': 1, 'PandorasItemsIIMinus': 1, 'PandorasItemsIIPlus': 4, 'PandorasItemsIIPlusPlus': 7,
    'QuickStreaks': 2, 'Royalties': 2, 'Slammin': 3, 'SlamminPlus': 4,
    'SpreadingRootsPlus': 2, 'TheTraitTree': 2, 'TheTraitTreePlus': 4,
    'ThreeFourTime': 3, 'TradeSector': 2, 'TradeSectorPlus': 8,
    'UrfsGrabBag': 5, 'YoungAndWildAndFree': 5,
}


class EconomyEdges(unittest.TestCase):
    def offer(self, cid):
        game = Match(57)
        p = game.players[0]
        row = AUGMENTS[cid]
        tier = int(row['tier'][-1])
        tags = row.get('tags', [])
        rounds = [i for i, name in enumerate(('Early', 'Mid', 'Late'))
                  if 'Augment.RoundVariant.' + name in tags]
        game.stage, game.round = RULES['augment_rounds'][max(rounds or [1])]
        p.level, p.gold, p.hp = 2 * game.stage, 83, 74
        # Existing combat history must not count toward the new augment.
        game.combat_index = 3 + (game.stage - 2) * 6 + game.round - 1
        p.rounds_fought = (game.stage - 2) * 5 + game.round - 1
        p.progress['player_damage'] = 17
        trait = row.get('trait')
        if trait and not game.trait_units(p, trait):
            champ = min(c for c, v in CHAMPIONS.items()
                        if trait in v['traits'] and c not in game.unlocks)
            unit = game.acquire(p, champ, grant=True)
            game.move_piece(p, p.slots.index(unit), 0)
        for slot, champ in zip((1, 22, 36), ('DA_Olaf19', 'DA_Ezreal19', 'DA_Sett19')):
            unit = game.acquire(p, champ)
            game.move_piece(p, p.slots.index(unit), slot)
        game.phase = 'augment'
        p.augment_offers = [game.offer_augment(p, tier, SUPPORTED - {cid})]
        for _ in range(2):
            p.augment_offers.insert(0, game.offer_augment(p, tier, p.augment_offers))
        return game, p

    def rejected(self, game, p, kind, index):
        before = deepcopy(game.players), game.pool.available.copy(), game.rng.getstate(), len(game.events)
        with self.assertRaises(IllegalAction):
            game.apply(p.index, {'type': kind, 'index': index})
        self.assertEqual((game.players, game.pool.available, game.rng.getstate(), len(game.events)), before)

    def reroll(self, cid):
        game, p = self.offer(cid)
        expected = deepcopy(p)
        self.rejected(game, p, 'choose_augment', 3)
        game.apply(0, {'type': 'reroll_augment', 'index': 2})
        replacement = p.augment_offers[2]
        self.assertNotIn(replacement, expected.augment_offers)
        self.assertEqual(AUGMENTS[replacement]['tier'], AUGMENTS[cid]['tier'])
        expected.augment_offers[2] = replacement
        expected.augment_rerolled.add(2)
        self.assertEqual(p, expected)
        self.rejected(game, p, 'reroll_augment', 2)
        game.pool.audit(game)

    def settle_choices(self, game, p):
        for _ in range(20):
            if not p.choices:
                return
            choice = p.choices[0]
            index = 5 if choice['kind'] == 'shop' else len(choice['options']) - 1
            game.apply(0, {'type': 'choose_item', 'index': index})
        self.fail('Unresolved armory')

    def comeback(self, cid):
        game, p = self.offer(cid)
        initial, items = p.gold, len(p.items)
        game.apply(0, {'type': 'choose_augment', 'index': 2})
        if not any(token in cid for token in ('BlindBox', 'Destiny', 'PandorasBox')):
            self.assertEqual(p.augments, [cid])
        if cid.startswith('DA_19_') and cid.endswith(('Crown', 'Circlet')):
            self.assertEqual(len(p.items) - items, 2)
            self.assertEqual([game.emblem_traits[i] for i in p.items if i in game.emblem_traits],
                             [[AUGMENTS[cid]['trait']]])
        if cid[3:] in GOLD:
            self.assertEqual(p.gold - initial, GOLD[cid[3:]])
        self.settle_choices(game, p)
        self.rejected(game, p, 'choose_augment', 2)
        active, = p.augments
        state = p.augment_state[active]
        self.assertEqual(state['selected_fights'], p.rounds_fought)
        self.assertEqual(state['selected_combat_round'], game.combat_index)
        name = active[3:]
        opponent = game.players[1]
        for won in (False, True):
            side = int(not won)
            replay = {'team_outcomes': ['win', 'loss'], 'snapshots': [
                {'units': [{'id': '0:0', 'alive': True, 'team': 0}]}]}
            before = {x.index: x.hp for x in game.players}
            gold, rolls = p.gold, p.free_rerolls
            game.apply_outcome(p, replay, side, before, opponent)
            damage = (RULES['player_damage'][str(game.stage)] + 1) * (2 if name == 'CursedCrown' else 1)
            self.assertEqual(before[0] - p.hp, 0 if won else damage)
            self.assertEqual(p.streak, (2 if name == 'QuickStreaks' else 1) * (1 if won else -1))
            if name in ('CalculatedLoss', 'KeepingTempo', 'Kingslayer', '19_PyramidScheme'):
                bonus = {'CalculatedLoss': 2, '19_PyramidScheme': 1} if not won else {'Kingslayer': 6}
                self.assertEqual(p.gold - gold, int(won) + bonus.get(name, 0))
                self.assertEqual(p.free_rerolls - rolls, int(name == ('KeepingTempo' if won else 'CalculatedLoss')))
            self.settle_choices(game, p)
            game.pool.audit(game)
            if won:
                break
            gold, rolls = p.gold, p.free_rerolls
            interest = p.progress.get('interest_earned', 0)
            last = deepcopy(p.slots[36])
            items = p.items.copy()
            game.combat_index += 1
            game.advance_round()
            if name == 'Expedition':
                self.assertNotIn(last, p.units)
                self.assertEqual(state['consumed'], last.cost * last.copies)
            elif name == 'PandorasBench':
                rerolled = p.slots[36]
                self.assertNotEqual(rerolled.champion, last.champion)  # Seed 57 rolls Varus.
                self.assertEqual((rerolled.cost, rerolled.star), (last.cost, last.star))
            elif name == 'Replication':
                self.assertCountEqual(p.items, items + [state['component']])
            elif name == 'BuriedTreasuresIII':
                self.assertEqual(len(p.items), len(items) + 1)
            cap = {'HedgeFund': 10, 'Hustler': 0, 'GoingLong': 0}.get(name, 5)
            earned = min(gold // 10, cap)
            self.assertEqual(p.progress['interest_earned'] - interest, earned)
            extra = {'MoneyMonsoon': 7, 'Royalties': 2, 'Hustler': 3, 'QuickStreaks': 1,
                     '19_PyramidScheme': 2}.get(name, 0)
            self.assertEqual(p.gold - gold, 5 + earned + extra)
            rerolls = {'CommerceCore': 3, 'TradeSector': 1, 'TradeSectorPlus': 1,
                       'PatienceIsAVirtue': 1, 'InvestedPlus': 3, 'InvestedPlusPlus': 3}
            self.assertEqual(p.free_rerolls - rolls, rerolls.get(name, 0))
            self.settle_choices(game, p)
        with self.assertRaisesRegex(RuntimeError, 'Supported augment pool exhausted'):
            game.offer_augment(p, int(AUGMENTS[active]['tier'][-1]), SUPPORTED - {active})


for augment in sorted(ELIGIBLE):
    for scenario in (EconomyEdges.reroll, EconomyEdges.comeback):
        test_name = f'test_{scenario.__name__}_{augment.replace("+", "_plus")}'
        setattr(EconomyEdges, test_name, lambda self, run=scenario, cid=augment: run(self, cid))
