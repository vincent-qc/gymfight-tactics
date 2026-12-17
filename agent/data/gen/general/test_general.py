"""Run from the repository root with python agent/data/gen/general/test_general.py."""
from pathlib import Path
import tempfile
import unittest

import numpy as np

import matchups as m
from agent.data import load_episode
from env.game.augments import MODE_EXCLUDED
from env.game.gym import ACTIONS


class MatchupTests(unittest.TestCase):
    def test_three_prismatic_solo_augments(self):
        env, _, _, _ = m.setup(1920, 'items', 1, 1)
        self.assertEqual(list(env.game.augment_pattern), [3, 3, 3])
        for player in env.game.living_players:
            self.assertEqual(len(set(player.augments)), 3)
            self.assertFalse(MODE_EXCLUDED.intersection(player.augments))
            env.game.combat_augments(player, 0)

    def test_solo_and_replayable(self):
        for i, kind in enumerate(m.KINDS):
            job = (i, kind, 8, 2)
            x, n = m.features(job)
            env, p, plans, opponents = m.setup(*job)
            self.assertEqual(n, 2)
            self.assertTrue(all(not MODE_EXCLUDED.intersection(pl.augments) for pl in env.game.players))
            self.assertGreater(len(plans), 1)
            self.assertEqual(len(x), n*len(plans))
            for j, actions in enumerate(plans):
                unit_state = m.alternate(env.game, p, actions)
                np.testing.assert_array_equal(x[n*j, 0], m.encode(unit_state, env.game.stage))
            np.testing.assert_array_equal(x[0, 0], m.encode(p, env.game.stage))

    def test_transactions_change_board_and_replay(self):
        for kind in m.ECON:
            for seed in range(5):
                env, p, plans, _ = m.setup(seed, kind, 1, 1)
                before = m.encode(p, env.game.stage)
                after = m.encode(m.alternate(env.game, p, plans[1]), env.game.stage)
                np.testing.assert_array_equal(before, m.encode(p, env.game.stage))
                self.assertFalse(np.array_equal(before[:9], after[:9]))
                for action in plans[1]:
                    env.game.apply(p.index, action)
                np.testing.assert_array_equal(after, m.encode(p, env.game.stage))

    def test_rank_label_shared_seeds(self):
        from unittest.mock import patch
        job = (4, 'positions', 1, 1)
        with patch.object(m, 'simulate', return_value=[1, 1, 0, 100, 0]) as sim:
            x, y, confidence = m.rank_label((job, 3))
        seeds = [c.args[-1] for c in sim.call_args_list]
        self.assertEqual(seeds[:3], seeds[3:])
        self.assertEqual(len(set(seeds)), 3)
        self.assertEqual(confidence, 0)
        np.testing.assert_array_equal(x, m.features(job)[0])
        np.testing.assert_array_equal(y[0], y[1])

    def test_pair_alignment(self):
        job = (4, 'positions', 1, 1)
        x, y = m.label((job, 1))
        np.testing.assert_array_equal(m.features(job)[0], x)
        self.assertEqual(y.shape, (2, 5))
        self.assertTrue(np.isfinite(y).all())

    def test_reject_ties_and_save_legal_actions(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            for i, kind in enumerate(m.KINDS):
                task = ((i, kind, 2, 1), [1], 1, Path(tmp), .001)
                scores = np.zeros((2, 5))
                with patch.object(m, 'outcomes', return_value=scores):
                    self.assertEqual(m.verify(task), (0, 2))
                    scores[1, 0] = 1
                    count, calls = m.verify(task)
                demo = load_episode(Path(tmp)/f'{kind}-{i}.npz')
                self.assertEqual(count, len(demo['labels']))
                self.assertEqual(calls, 2)
                action = ACTIONS[demo['labels'][-1]]
                self.assertEqual(action['type'], 'equip' if kind == 'items' else 'move')


if __name__ == '__main__':
    unittest.main()
