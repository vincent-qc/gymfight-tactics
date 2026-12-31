"""Planning actions for item removers and Scissor Salvager."""
import unittest

from env.game.gym import TFTEnv
from env.game.state import ARTIFACTS, COMPLETED, COMPONENTS, EMBLEMS, RADIANT, IllegalAction


REMOVER = 'DA_Consumable_ItemRemover'
GOLDEN = 'DA_Consumable_GoldenItemRemover'
SALVAGER = 'DA_ScissorSalvager'
SWORD = 'DA_Component_BFSword'
TEAR = 'DA_Component_TearOfTheGoddess'


class RemoverTests(unittest.TestCase):
    def setUp(self):
        self.env = TFTEnv(domain_randomization=False)
        self.env.reset(seed=7)
        self.game = self.env.game
        self.p = self.game.players[0]
        self.p.items.clear()
        self.slot, self.board = self.p.board[0]
        self.bench = self.game.acquire(self.p, 'DA_Braum19')

    def use(self, kind, slot, valid=True):
        if kind == SALVAGER:
            action = {'type': 'equip', 'item': self.p.items.index(kind), 'slot': slot}
        else:
            action = {'type': 'consumable', 'consumable': kind, 'slot': slot}
        self.assertEqual(bool(self.env.action_masks()[self.env.action_id(action)]), valid)
        if valid:
            self.game.apply(0, action)
        else:
            before = self.p.snapshot(True)
            with self.assertRaises(IllegalAction):
                self.game.apply(0, action)
            self.assertEqual(self.p.snapshot(True), before)

    def test_regular_remover_returns_intact_gear_and_spends_one_charge(self):
        self.game.add_item(self.p, REMOVER)
        self.game.reward_token(self.p, 'Magnetic Remover')
        self.assertEqual(self.p.consumables, {'remover': 2})
        self.use('remover', 28, valid=False)
        self.bench.items = ['DA_Deathblade', 'DA_BlueBuff', SWORD]
        self.use('remover', 28)
        self.assertEqual(self.bench.items, [])
        self.assertCountEqual(self.p.items, ['DA_Deathblade', 'DA_BlueBuff', SWORD])
        self.assertEqual(self.p.consumables['remover'], 1)
        self.board.items = [TEAR]
        self.use('remover', self.slot)
        self.assertEqual(self.p.consumables['remover'], 0)
        self.board.items = [SWORD]
        self.use('remover', self.slot, valid=False)

    def test_golden_converts_only_future_removers_across_grant_routes(self):
        self.game.reward_token(self.p, 'Item Remover')
        self.game.add_item(self.p, GOLDEN)
        self.game.add_item(self.p, REMOVER)
        self.game.reward_token(self.p, '2x Magnetic Remover')
        self.game.grant_reward_token(self.p, '3× Item Remover')
        self.assertEqual(self.p.consumables, {'remover': 1, 'golden_remover': 1, 'reforger': 6})
        self.board.items = [SWORD]
        self.use('remover', self.slot)
        self.assertEqual(self.p.items, [SWORD])
        self.assertEqual(self.p.consumables['remover'], 0)

    def test_named_golden_is_reusable_and_preserves_overflow(self):
        self.game.reward_token(self.p, 'Golden Item Remover')
        self.p.items = [TEAR] * 19
        self.board.items = ['DA_BlueBuff', 'DA_Deathblade']
        self.bench.items = [SWORD]
        self.use('golden_remover', self.slot)
        self.use('golden_remover', self.slot, valid=False)
        self.use('golden_remover', 28)
        self.assertEqual(self.p.consumables['golden_remover'], 1)
        self.assertEqual((self.board.items, self.bench.items), ([], []))
        self.assertEqual((len(self.p.items), len(self.p.overflow_items)), (20, 2))
        self.assertCountEqual(self.p.items + self.p.overflow_items,
                              [TEAR] * 19 + ['DA_BlueBuff', 'DA_Deathblade', SWORD])

    def test_golden_converts_generic_and_special_augment_grants(self):
        for augment in ('DA_Min_Max', 'DA_Recombobulator', 'DA_AllThatShimmers'):
            self.p.augment_offers = [augment]
            self.game.select_augment(self.p, 0)
        self.assertEqual(self.p.consumables, {'golden_remover': 1, 'reforger': 3})

    def test_reforger_charges_reroll_only_supported_inventory_slots(self):
        pools = (COMPONENTS, ARTIFACTS, COMPLETED, EMBLEMS, RADIANT)
        self.p.items = [pool[0] for pool in pools] + [SALVAGER]
        self.game.add_item(self.p, 'DA_Reforger')
        self.game.reward_token(self.p, 'Golden Item Remover')
        self.game.grant_reward_token(self.p, '4× Item Remover')
        self.assertEqual(self.p.consumables['reforger'], 5)
        self.use('reforger', 5, valid=False)
        for slot, pool in enumerate(pools):
            self.use('reforger', slot)
            self.assertIn(self.p.items[slot], pool)
            self.assertNotEqual(self.p.items[slot], pool[0])
        self.use('reforger', 0, valid=False)
        self.assertEqual(self.p.items[-1], SALVAGER)

    def test_salvager_needs_gear_and_preserves_exempt_recipes(self):
        self.game.add_item(self.p, SALVAGER)
        self.use(SALVAGER, 36, valid=False)
        self.use(SALVAGER, self.slot, valid=False)
        exempt = ['DA_TacticiansCrown', 'DA_Arcanist19_Emblem']
        self.board.items = exempt + ['DA_Deathblade']
        self.use(SALVAGER, self.slot)
        self.assertEqual(self.board.items, [])
        self.assertCountEqual(self.p.items, exempt + [SWORD, SWORD])

    def test_salvager_breaks_multiple_recipes_and_keeps_artifact_with_full_inventory(self):
        artifact = 'DA_Artifact_BlightingJewel'
        self.bench.items = ['DA_Deathblade', 'DA_BlueBuff', artifact]
        self.p.items = ['DA_Component_ChainVest'] * 19
        self.game.add_item(self.p, SALVAGER)
        self.use(SALVAGER, 28)
        self.assertEqual(self.bench.items, [])
        self.assertEqual((len(self.p.items), len(self.p.overflow_items)), (20, 4))
        self.assertCountEqual(self.p.items + self.p.overflow_items,
                              ['DA_Component_ChainVest'] * 19 + [artifact, SWORD, SWORD, TEAR, TEAR])
