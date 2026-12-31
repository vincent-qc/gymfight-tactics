"""Item reward boundaries relative to selection, including intervening PvE fights."""
import unittest

from env.combat.items import TACTICIANS, resolve
from env.game.augments import SUPPORTED
from env.game.engine import Match
from env.game.state import ARTIFACTS, AUGMENTS, COMPLETED, COMPONENTS, EMBLEMS, ITEMS, RADIANT, RULES, IllegalAction


class ItemGrantTests(unittest.TestCase):
    def test_emblem_anvils_and_reforges_distinguish_traits_not_aliases(self):
        game = Match(45)
        p = game.players[0]
        game.offer_anvil(p, 'emblem')
        self.assertEqual(len({ITEMS[i]['name'] for i in p.choices[0]['options']}), 4)
        self.assertEqual(len({ITEMS[i]['name'] for i in EMBLEMS}), len(EMBLEMS))
        game = Match(12)
        p = game.players[0]
        p.items = ['TFT_Emblem_CHANGEME']
        p.consumables['reforger'] = 1
        game.use_consumable(p, 'reforger', 0)
        self.assertIn(p.items[0], EMBLEMS)
        self.assertNotEqual(ITEMS[p.items[0]]['name'], 'Prodigy Emblem')

    def test_pandora_and_reforger_preserve_each_item_family(self):
        game, p = self.select('PandorasItemsI', 2)
        pools = (ARTIFACTS, EMBLEMS, TACTICIANS, RADIANT, COMPLETED, COMPONENTS)
        scroll = 'DA_Heavenscale19_DangerousItem'
        p.items = [pool[0] for pool in pools] + [scroll]
        game.round_augments(p)
        p.consumables['reforger'] = len(p.items)
        for slot, pool in enumerate(pools):
            before = p.items[slot]
            self.assertIn(before, pool)
            game.use_consumable(p, 'reforger', slot)
            self.assertIn(p.items[slot], pool)
            self.assertNotEqual(p.items[slot], before)
        with self.assertRaises(IllegalAction):
            game.use_consumable(p, 'reforger', len(pools))
        self.assertEqual(p.items[-1], scroll)
        self.assertEqual(p.consumables['reforger'], 1)

    def test_pandoras_box_rerolls_valid_equipped_sets(self):
        game = Match(23)
        for _ in range(64):
            rolled = game.roll_items(['DA_Deathblade', 'DA_WarmogsArmor', 'DA_InfinityEdge'], equipped=True)
            self.assertNotIn('DA_ThiefsGloves', rolled)
            self.assertEqual(resolve(rolled), rolled)

    def select(self, name, stage):
        game = Match(23)
        p = game.players[0]
        p.items.clear()
        p.gold = 0
        p.rounds_fought = 4 * (stage - 2)
        game.combat_index = p.rounds_fought + 3
        game.stage, game.round = RULES['augment_rounds'][stage - 2]
        game.phase = 'augment'
        cid = 'DA_' + name
        tier = int(AUGMENTS[cid]['tier'][-1])
        p.augment_offers = [game.offer_augment(p, tier, SUPPORTED - {cid})]
        game.apply(0, {'type': 'choose_augment', 'index': 0})
        return game, p

    def timeline(self, name, stage, fights):
        game, p = self.select(name, stage)
        for age in range(fights + 1):
            if age:
                p.rounds_fought += 1
                game.after_fight_augments(p, age % 2 == 0, True, game.players[1])
                game.combat_index += 1
                game.round_augments(p)
            yield game, p, age
            # PvE at the payout boundary must neither repeat it nor advance the counter.
            before = (list(p.items), dict(p.consumables), list(p.choices))
            game.after_fight_augments(p, True, False)
            game.combat_index += 1
            game.round_augments(p)
            self.assertEqual((p.items, p.consumables, p.choices), before, f'PvE after {age} PvP fights')

    def test_nested_anvils_pay_gold_only_after_both_choices(self):
        for name, stage, gold in [('NestingAnvils', 3, 6), ('NestingAnvilsPlus', 4, 8)]:
            with self.subTest(augment=name):
                game, p = self.select(name, stage)
                selected = []
                for source, pool in [('artifact', ARTIFACTS), ('component', COMPONENTS)]:
                    self.assertEqual(p.gold, 0)
                    choice, = p.choices
                    self.assertEqual(choice['source'], source)
                    self.assertTrue(set(choice['options']) <= set(pool))
                    selected.append(choice['options'][1])
                    game.apply(0, {'type': 'choose_item', 'index': 1})
                    self.assertEqual(p.items, selected)
                self.assertEqual((p.gold, p.choices), (gold, []))

    def test_replication_copies_the_chosen_component_twice(self):
        for index in range(3):
            game, p = self.select('Replication', 2)
            chosen = p.choices[0]['options'][index]
            game.apply(0, {'type': 'choose_item', 'index': index})
            for count in (1, 2, 3, 3):
                self.assertEqual(p.items, [chosen] * count)
                game.combat_index += 1
                game.round_augments(p)

    def test_smiths_grant_matching_recipes_now_and_next_round(self):
        for name, part in [('Staffsmith', 'NeedlesslyLargeRod'), ('Swordsmith', 'BFSword'),
                           ('BeltSmith2', 'GiantsBelt')]:
            with self.subTest(augment=name):
                game, p = self.select(name, 4)
                for count in (1, 2, 2):
                    self.assertEqual(len(p.items), count)
                    for item in p.items:
                        self.assertIn(item, COMPLETED)
                        self.assertIn('DA_Component_' + part, ITEMS[item]['components'])
                    game.combat_index += 1
                    game.round_augments(p)

    def test_emblem_and_component_deliveries_stop_on_time(self):
        for name, delay, pool, last in [('BuriedTreasuresIII', 6, COMPONENTS, COMPONENTS),
                                        ('SpreadingRoots', 3, EMBLEMS, EMBLEMS),
                                        ('TacticiansKitchen', 3, EMBLEMS, ['DA_TacticiansCape'])]:
            with self.subTest(augment=name):
                game, p = self.select(name, 2)
                self.assertIn(p.items[0], pool)
                for age in range(delay + 2):
                    count = min(age, delay) if name == 'BuriedTreasuresIII' else int(age >= delay)
                    self.assertEqual(len(p.items), 1 + count)
                    self.assertTrue(set(p.items[1:]) <= set(last))
                    game.combat_index += 1
                    game.round_augments(p)

    def test_one_time_item_grants(self):
        gloves = 'DA_ThiefsGloves'
        for name, stage, first, count, delay, later in (
            ('CasterApprentice', 3, 'DA_Component_TearOfTheGoddess', 1, 3, 'DA_Component_NeedlesslyLargeRod'),
            ('FighterApprentice', 3, 'DA_Component_SparringGloves', 1, 3, 'DA_Component_ChainVest'),
            ('MarksmanApprentice', 3, 'DA_Component_RecurveBow', 1, 3, 'DA_Component_BFSword'),
            ('TankApprentice', 3, 'DA_Component_GiantsBelt', 1, 3, 'DA_Component_NegatronCloak'),
            ('BandOfThievesII', 2, gloves, 2, 5, gloves),
            ('BandOfThievesIIPlus', 3, gloves, 2, 5, gloves),
            ('BandOfThievesIIPlusPlus', 4, gloves, 2, 3, gloves),
            ('LuckyGlovesPlus', 3, 'DA_Component_SparringGloves', 2, 4, 'DA_Component_SparringGloves'),
            ('ShimmerscaleEssence', 2, 'DA_Artifact_GamblersBlade', 1, 6, 'DA_Artifact_MogulsMail'),
        ):
            with self.subTest(augment=name):
                for _, p, age in self.timeline(name, stage, 2 * delay):
                    self.assertEqual(p.items, [first] * count + ([later] if age >= delay else []), age)

    def test_team_building(self):
        for _, p, age in self.timeline('TeamBuilding', 3, 10):
            self.assertEqual(p.consumables, {'lesser_duplicator': 1 + int(age >= 5)}, age)

    def test_salvage_bin_does_not_pay_early_or_repeat(self):
        for name, stage, delay in [('SalvageBin', 2, 8), ('SalvageBinPlus', 3, 4)]:
            with self.subTest(augment=name):
                for _, p, age in self.timeline(name, stage, 2 * delay):
                    self.assertEqual(len(p.items), 1 + int(age >= delay), age)
                    if age >= delay:
                        self.assertIn(p.items[1], COMPONENTS)

    def test_anvil_payouts(self):
        for name, source, ages in (
            ('LatentForge', 'artifact', (8,)),
            ('LivingForge', 'artifact', (0, 10, 20)),
            ('WorldTour', 'completed', (7, 14)),
        ):
            with self.subTest(augment=name):
                for game, p, age in self.timeline(name, 2, max(16, ages[-1] + 1)):
                    self.assertEqual([c['source'] for c in p.choices], [source] if age in ages else [], age)
                    if p.choices:
                        pool = ARTIFACTS if source == 'artifact' else COMPLETED
                        self.assertTrue(set(p.choices[0]['options']) <= set(pool))
                        game.apply(0, {'type': 'choose_item', 'index': 0})
                    self.assertEqual(len(p.items), sum(n <= age for n in ages))
