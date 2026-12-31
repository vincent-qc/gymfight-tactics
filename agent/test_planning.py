"""Ordered rollout masks, unit budgets and phase interruptions."""
import sys
import unittest
from unittest.mock import patch

import numpy as np

from agent import cli
from agent.planning import END, OrderedPlanningEnv
from env.game.gym import ACTIONS, TFTEnv


class OrderedPlanningTests(unittest.TestCase):
    def setUp(self):
        self.env = OrderedPlanningEnv(domain_randomization=False)
        self.env.reset(seed=76)
        self.p = self.env.game.players[0]

    def action(self, kind, **fields):
        return self.env.action_id(dict(type=kind, **fields))

    def move(self, src, dst):
        return self.action('move', source=src, target=dst)

    def play(self, action):
        obs, _, done, truncated, info = self.env.step(action)
        self.assertFalse(done or truncated or info['illegal'])
        np.testing.assert_array_equal(obs['action_mask'], self.env.action_masks())
        return info['planning_stage']

    def test_pass_without_spending_and_reset_after_combat(self):
        shop = self.env.action_masks()
        gold = self.p.gold
        self.assertTrue(shop[self.action('reroll')])
        self.assertFalse(shop[self.move(3, 4)])
        self.assertTrue(TFTEnv.action_masks(self.env, 1)[self.move(3, 4)])
        np.testing.assert_array_equal(self.env.action_masks(1), TFTEnv.action_masks(self.env, 1))
        self.assertEqual(self.play(END), 'position')
        self.assertEqual(self.p.gold, gold)
        self.assertFalse(self.env.action_masks()[self.action('reroll')])
        self.play(self.move(3, 4))
        equip = self.action('equip', item=0, slot=4)
        self.assertFalse(self.env.action_masks()[equip])
        self.assertEqual(self.play(END), 'items')
        self.assertTrue(self.env.action_masks()[equip])
        self.assertFalse(self.env.action_masks()[self.move(4, 3)])
        self.play(equip)
        before = self.env.game.round_index
        self.assertEqual(self.play(END), 'shop')
        self.assertGreater(self.env.game.round_index, before)
        self.play(END)
        self.assertTrue(self.env.action_masks()[self.move(4, 3)])

    def test_individual_copies_and_swap_target(self):
        self.p.level = 3
        self.env.game.acquire(self.p, self.p.slots[3].champion)
        self.play(END)
        self.play(self.move(3, 4))
        self.assertTrue(self.env.action_masks()[self.move(28, 3)])
        self.assertFalse(self.env.action_masks()[self.move(28, 4)])
        self.assertEqual(self.env.step(self.move(28, 4))[-1]['illegal'], 'masked action')
        self.play(self.move(28, 3))
        self.assertFalse(self.env.action_masks()[self.move(3, 5)])

    def test_swap_consumes_both_budgets_and_snapshot_restores_them(self):
        self.env = OrderedPlanningEnv(moves_per_unit=2, domain_randomization=False)
        self.env.reset(seed=76)
        p = self.env.game.players[0]
        self.env.game.acquire(p, 'DA_Olaf19')
        self.play(END)
        self.play(self.move(3, 28))
        saved = self.env.get_state()
        self.play(self.move(28, 3))
        self.assertFalse(self.env.action_masks()[self.move(3, 4)])
        self.assertFalse(self.env.action_masks()[self.move(28, 29)])
        self.play(END)
        self.env.set_state(saved)
        self.assertEqual(self.play(self.move(28, 3)), 'position')
        self.assertFalse(self.env.action_masks()[self.move(28, 3)])

    def test_mandatory_choosing_and_masks_survive_interrupts(self):
        lock = self.action('lock')
        self.play(lock)
        self.assertFalse(self.env.action_masks()[lock])
        self.play(END)
        self.play(self.move(3, 5))
        self.env.game.offer_anvil(self.p)
        self.assertEqual({ACTIONS[i]['type'] for i in np.flatnonzero(self.env.action_masks())},
                         {'choose_item'})
        self.assertEqual(self.play(self.action('choose_item', index=0)), 'position')
        self.assertFalse(self.env.action_masks()[self.move(5, 3)])
        self.play(self.action('record_side', side='B'))
        self.assertFalse(self.env.action_masks()[self.action('record_side', side='A')])
        self.env.reset(seed=76)
        self.assertTrue(self.env.action_masks()[lock])

    def test_episode_limit_counts_passes(self):
        self.env.max_steps = 1
        _, _, done, truncated, info = self.env.step(END)
        self.assertTrue(truncated)
        self.assertFalse(done or info['forced_end'])
        with self.assertRaises(RuntimeError):
            self.env.step(END)

    def test_late_capacity_change_allows_only_a_recovery_sale(self):
        g, p = self.env.game, self.p
        self.play(END)
        self.play(END)
        # Model losing a team slot with a full bench and no remaining gear.
        p.items.clear()
        p.level = 2
        g.acquire(p, 'DA_Olaf19')
        g.move_piece(p, 28, 5)
        for cid in g.pool.available:
            if len(p.bench) == 9:
                break
            if not p.has(cid):
                g.acquire(p, cid)
        p.level = 1
        kinds = {ACTIONS[i]['type'] for i in np.flatnonzero(self.env.action_masks())}
        self.assertEqual(kinds, {'sell'})
        self.assertEqual(self.play(self.action('sell', slot=28)), 'items')
        self.assertTrue(self.env.action_masks()[END])

    def test_cli_configuration(self):
        args = ['agent', '--expert', 'teacher:choose', '--ordered-planning', '2']
        with patch.object(sys, 'argv', args):
            self.assertEqual(cli.parse().ordered_planning, 2)
        with self.assertRaises(ValueError):
            OrderedPlanningEnv(moves_per_unit=0)
