"""Champion duplicator grants, action legality and copy settlement."""
import unittest

from env.game.gym import CONSUMABLES, TFTEnv
from env.game.state import IllegalAction


def action(kind, slot):
    return {'type': 'consumable', 'consumable': kind, 'slot': slot}


class DuplicatorTests(unittest.TestCase):
    def setUp(self):
        self.env = TFTEnv(domain_randomization=False)
        self.env.reset(seed=7)
        self.game = self.env.game
        self.player = self.game.players[0]
        for unit in self.player.units:
            self.game.pool.put(unit.champion, unit.pool_copies)
        self.player.slots = [None] * 37

    def tearDown(self):
        self.assertTrue(self.game.pool.audit(self.game))

    def assert_rejected(self, kind, slot):
        p = self.player
        request = action(kind, slot)
        self.assertFalse(self.env.action_masks()[self.env.action_id(request)])
        before = p.snapshot(True)
        with self.assertRaises(IllegalAction):
            self.game.apply(0, request)
        self.assertEqual(p.snapshot(True), before)

    def test_item_ids_share_observed_charges_and_tiny_alias_stacks(self):
        p = self.player
        items = p.items.copy()
        for item in ('DA_Consumable_ChampionDuplicator', 'DA_Consumable_LesserChampionDuplicator',
                     'DA_Consumable_TinyChampionDuplicator', 'TFT_Consumable_ChampionDuplicator_I'):
            self.game.add_item(p, item)
        self.assertEqual(p.items, items)
        self.assertEqual(p.consumables, {'duplicator': 1, 'lesser_duplicator': 1, 'tiny_duplicator': 2})
        self.game.acquire(p, 'DA_Gnar19')
        index = self.env.action_id(action('tiny_duplicator', 28))
        obs = self.env.observe()
        for remaining in (1, 0):
            self.assertTrue(obs['action_mask'][index])
            obs, *_ = self.env.step(index)
            self.assertEqual(obs['consumables'][CONSUMABLES.index('tiny_duplicator')], remaining)
        self.assertEqual((len(p.bench), p.slots[28].star), (1, 2))
        self.assert_rejected('tiny_duplicator', 28)

    def test_cost_boundaries_and_empty_target(self):
        p = self.player
        for cid in ('DA_Gnar19', 'DA_Annie19', 'DA_Braum19', 'DA_Alistar19', 'DA_DrMundo19'):
            self.game.acquire(p, cid)
        for kind, allowed, rejected in (('tiny_duplicator', 28, 29),
                                        ('lesser_duplicator', 30, 31),
                                        ('duplicator', 32, 36)):
            with self.subTest(kind=kind):
                p.consumables[kind] = 1
                self.assert_rejected(kind, rejected)
                request = action(kind, allowed)
                self.assertTrue(self.env.action_masks()[self.env.action_id(request)])
                self.game.apply(0, request)
                self.assertEqual(p.bench[-1][1].champion, p.slots[allowed].champion)
                self.assertEqual(p.consumables[kind], 0)

    def test_board_target_creates_fresh_one_star_on_bench(self):
        p = self.player
        original = self.game.acquire(p, 'DA_Braum19', star=2, items=['DA_Component_BFSword'])
        p.slots[3], p.slots[28] = original, None
        original.permanent_health = 50
        self.game.reward_token(p, 'Lesser Champion Duplicator')
        self.game.apply(0, action('lesser_duplicator', 3))
        copy = p.slots[28]
        self.assertIs(p.slots[3], original)
        self.assertEqual((original.star, original.items), (2, ['DA_Component_BFSword']))
        self.assertNotEqual(copy.uid, original.uid)
        self.assertEqual((copy.champion, copy.star, copy.items, copy.permanent_health),
                         (original.champion, 1, [], 0))

    def test_full_bench_only_permits_immediate_merge_and_settles_chain(self):
        p = self.player
        cid = 'DA_Gnar19'
        before = self.game.pool.available[cid]
        for _ in range(8):
            self.game.acquire(p, cid)
        for other in ('DA_Annie19', 'DA_Ashe19', 'DA_Braum19', 'DA_Alistar19', 'DA_Kayn19'):
            self.game.acquire(p, other)
        self.assertEqual(len(p.bench), 9)
        self.game.reward_token(p, 'Champion Duplicator')
        self.assert_rejected('duplicator', 36)
        self.game.apply(0, action('duplicator', 28))
        self.assertEqual((len(p.slots), len(p.bench), p.overflow_units), (37, 6, []))
        self.assertEqual((p.slots[28].star, p.slots[28].pool_copies), (3, 9))
        self.game.apply(0, {'type': 'sell', 'slot': 28})
        self.assertEqual(self.game.pool.available[cid], before)

    def test_duplicator_deal_grants_three_and_blocks_three_star_merge(self):
        p = self.player
        p.augment_offers = ['DA_DuplicatorDeal']
        self.game.select_augment(p, 0)
        self.assertEqual(p.consumables['duplicator'], 3)
        for _ in range(2):
            self.game.acquire(p, 'DA_Braum19', star=2)
        for _ in range(3):
            self.game.apply(0, action('duplicator', 28))
        self.assertEqual([u.star for u in p.units], [2, 2, 2])
        self.assert_rejected('duplicator', 28)

    def test_empty_pool_copy_does_not_restock_on_sale(self):
        p = self.player
        cid = 'DA_DrMundo19'
        self.game.acquire(p, cid)
        for _ in range(self.game.pool.available[cid]):
            self.game.acquire(self.game.players[1], cid)
        self.game.reward_token(p, 'Champion Duplicator')
        self.game.apply(0, action('duplicator', 28))
        self.assertEqual(p.slots[29].pool_copies, 0)
        self.game.apply(0, {'type': 'sell', 'slot': 29})
        self.assertEqual(self.game.pool.available[cid], 0)
