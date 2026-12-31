"""Small CPU checks using temporary fixtures and a scripted two-step environment."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import torch
from env.game.gym import ACTIONS, TFTEnv
from .actions import tables, N
from .data import episode, load_episode, save_episode
from .dagger import dagger, rollout
from .model import Policy, FIELDS
from .train import fit, restore, save_checkpoint


class TwoSteps:
    def __init__(self, obs):
        self.obs = obs

    def reset(self, seed):
        self.actions = []
        return self.obs, {}

    def step(self, action):
        self.actions.append(action)
        return self.obs, 0., False, len(self.actions) == 2, {}


class AgentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env = TFTEnv(domain_randomization=False)
        cls.obs, _ = cls.env.reset(seed=42)

    def setUp(self):
        torch.manual_seed(7)
        self.p = Policy(16, 1, 1, 24)
        self.opt = torch.optim.AdamW(self.p.parameters(), lr=.003)
        self.valid = np.flatnonzero(self.obs['action_mask'])

    def test_action_paths_and_real_mask(self):
        tree, paths = tables()
        self.assertTrue(torch.equal(tree[tuple(paths.T)], torch.arange(N)))
        obs, _ = self.env.reset(seed=42)
        action, memory = self.p.act(obs)
        self.assertTrue(obs['action_mask'][action])
        self.assertEqual(memory.shape, (1, 1, 24))
        self.assertIsNone(self.env.step(action)[-1]['illegal'])
        with self.assertRaises(ValueError):
            episode([obs], [int(np.flatnonzero(~obs['action_mask'].astype(bool))[0])])

    def test_forced_choices_and_joint_normalization(self):
        mask = np.zeros(N, dtype=bool)
        ids = [0, 4, 5, 48, 49, 90, N-1]
        mask[ids] = True
        obs = dict(self.obs, action_mask=mask)
        batch = {k: torch.as_tensor(np.stack([obs[k]]*len(ids)))[:, None] for k in FIELDS}
        labels = torch.tensor(ids)[:, None]
        actions, nll, _ = self.p(batch, labels=labels)
        self.assertTrue(torch.equal(actions, labels))
        self.assertAlmostEqual((-nll).exp().sum().item(), 1., places=5)
        for i in ids:
            mask[:] = False
            mask[i] = True
            self.assertEqual(self.p.act(obs, greedy=False)[0], i)

    def test_training_and_checkpoint(self):
        with tempfile.TemporaryDirectory() as temp:
            file = Path(temp) / 'demo.npz'
            demo = episode([self.obs]*3, [self.valid[0]]*3)
            save_episode(file, demo)
            metrics = fit(self.p, self.opt, [file, episode([self.obs], [self.valid[0]])],
                          steps=2, epochs=3)
            self.assertEqual(metrics[0]['decisions'], 4)
            self.assertLess(metrics[-1]['nll'], metrics[0]['nll'])
            ckpt = Path(temp) / 'policy.pt'
            save_checkpoint(ckpt, self.p, self.opt)
            model, opt = restore(ckpt)
            self.assertTrue(opt.state)
            self.assertTrue(torch.equal(model.act(self.obs)[1], self.p.act(self.obs)[1]))

    def test_exploration_is_seeded_masked_and_keeps_expert_labels(self):
        env = TwoSteps(self.obs)
        teacher = self.valid[0]
        expert = lambda obs: teacher
        args = dict(seed=31, beta=0, explore=1)
        first = rollout(env, self.p, expert, **args)
        second = rollout(env, self.p, expert, **args)
        np.testing.assert_array_equal(first['executed'], second['executed'])
        self.assertTrue((first['labels'] == teacher).all())
        self.assertTrue(np.isin(first['executed'], self.valid).all())
        self.assertTrue((first['executed'] != teacher).any())
        with patch('agent.dagger.explore_action', side_effect=AssertionError):
            rollout(env, self.p, expert, seed=31, beta=1, explore=1)
            rollout(env, self.p, expert, seed=31, beta=0, explore=0)
        with self.assertRaises(ValueError):
            rollout(env, self.p, expert, seed=31, beta=0, explore=1.1)

    def test_dagger(self):
        env = TwoSteps(self.obs)
        learner = self.p.act(self.obs)[0]
        teacher = next(a for a in self.valid if a != learner)
        expert = lambda obs: teacher
        result = rollout(env, self.p, expert, seed=3, beta=0)
        self.assertEqual(result['executed'][0], learner)
        self.assertTrue((result['labels'] == teacher).all())
        self.assertEqual(result['executed'].tolist(), env.actions)
        with tempfile.TemporaryDirectory() as temp:
            metrics = dagger(env, self.p, self.opt, expert, [result], temp, betas=[1, 0])
            self.assertEqual([m['epochs'][0]['decisions'] for m in metrics], [4, 6])
            first = load_episode(Path(temp) / 'round-0-seed-0.npz')
            self.assertTrue((first['executed'] == teacher).all())
