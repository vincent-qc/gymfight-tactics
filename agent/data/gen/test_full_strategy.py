"""Run from the repository root with python agent/data/gen/test_full_strategy.py."""
import unittest

import numpy as np
import torch

from full_strategy import SOLO, cases, generate, worker_env
from item_strategy import BOARDS, scenario
from agent.model import FIELDS, Policy
from env.game.gym import ACTIONS, AUGMENT_INDEX
from env.game.augments import MODE_EXCLUDED, RECEIVED_ONLY


class FullStrategyTests(unittest.TestCase):
    def test_all_actions_and_offers_train_with_real_masks(self):
        model = Policy(16, 1, 1, 24)
        model.eval()
        selected, ids, batch = set(), set(), []
        jobs = list(cases(90, include_special=True))
        for name, job in jobs:
            with self.subTest(case=name):
                demo = generate(**job)
                label = int(demo['labels'][0])
                self.assertEqual(label, demo['executed'][0])
                self.assertTrue(demo['action_mask'][0, label])
                if 'augment' in job:
                    action = ACTIONS[label]
                    self.assertEqual(action['type'], 'choose_augment')
                    self.assertEqual(demo['offers'][0, action['index']], AUGMENT_INDEX[job['augment']])
                    selected.add(job['augment'])
                else:
                    self.assertEqual(ACTIONS[label], job['action'])
                    ids.add(label)
                batch.append(demo)
                if len(batch) == 32 or name == jobs[-1][0]:
                    obs = {k: torch.as_tensor(np.stack([d[k] for d in batch])) for k in FIELDS}
                    labels = torch.as_tensor(np.stack([d['labels'] for d in batch]))
                    with torch.no_grad():
                        predicted, loss, _ = model(obs, labels=labels)
                    self.assertTrue(torch.equal(predicted, labels))
                    self.assertTrue(torch.isfinite(loss).all())
                    batch.clear()
        self.assertEqual(ids, set(range(len(ACTIONS))))
        self.assertEqual(selected, set(AUGMENT_INDEX))
        self.assertEqual(len(jobs), len(ids) + len(selected))

    def test_solo_boundary_and_prior_grants(self):
        regular = {job['augment'] for _, job in cases(3) if 'augment' in job}
        self.assertEqual(regular, SOLO)
        self.assertFalse(regular & (MODE_EXCLUDED | RECEIVED_ONLY))
        self.assertNotIn('DA_ComponentBuffet', regular)
        self.assertNotIn('DA_KnowYourEnemy', regular)
        env = worker_env()
        for turn, count in [(1, 2), (2, 2), (4, 3)]:
            scenario(env, 38, list(BOARDS)[3], 'late', turn=turn, before_pick=True)
            for p in env.game.living_players:
                self.assertEqual(len(p.augments), count)
                self.assertTrue(p.board)
                self.assertFalse(p.choices)
                for cid in p.augments:
                    self.assertIn(cid, regular)
                    self.assertIn('selected_round', p.augment_state[cid])
        self.assertTrue(env.game.pool.audit(env.game))

    def test_skip_shop_receives_a_gradient(self):
        action = dict(type='choose_item', index=5)
        data = generate(54, action=action)
        self.assertGreater(data['action_mask'].sum(), 1)
        model = Policy(16, 1, 1, 24)
        obs = {k: torch.as_tensor(data[k])[None] for k in FIELDS}
        _, cost, _ = model(obs, labels=torch.as_tensor(data['labels'])[None])
        cost.sum().backward()
        self.assertGreater(model.head.options.weight.grad[5].norm().item(), 0)


if __name__ == '__main__':
    unittest.main()
