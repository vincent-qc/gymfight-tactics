"""Local Monte Carlo behavior, including unfinished and no-attack fights."""
import io
import json
import unittest
from unittest.mock import patch

from training.monte_carlo import main, run, wilson


CASE = {"boards": [[{"champion": "Olaf", "position": [0, 3]}],
                   [{"champion": "Taric", "position": [0, 4]},
                    {"champion": "Taric", "position": [0, 3]}]]}


class MonteCarloTests(unittest.TestCase):
    def test_seeded_replay_and_batch(self):
        kwargs = dict(iterations=5, seed=4, domain_randomization=True, stage=3)
        first = run(CASE, **kwargs)
        self.assertEqual(first, run([CASE], **kwargs)[0])
        self.assertEqual(first["completed"], 5)
        self.assertEqual(first["settings"]["stage"], 3)
        self.assertTrue(first["settings"]["domain_randomization"])
        self.assertNotEqual(first["replay_sha256"], run(CASE, **dict(kwargs, seed=5))["replay_sha256"])
        self.assertEqual(sum(entry["count"] for entry in first["survivor_sets"]), 5)
        for dist in first["first_attack_targets"].values():
            self.assertEqual(sum(dist.values()), 5)
        self.assertEqual(set(first["first_attack_targets"]["0:0"]), {"1:0", "1:1"})

    def test_truncation_is_excluded(self):
        result = run(dict(CASE, max_time=.1), iterations=2)
        self.assertEqual(result["counts"], {"win": 0, "draw": 0, "loss": 0, "truncated": 2})
        self.assertEqual(result["completed"], 0)
        self.assertEqual(result["survivor_sets"], [])
        self.assertIsNone(result["win_rate"])
        self.assertIsNone(result["win_rate_95_wilson"])
        self.assertIsNone(result["duration_seconds"]["mean"])
        self.assertEqual(result["first_attack_targets"]["0:0"], {})

    def test_cli_batch_and_empty_board_outcomes(self):
        cases = [{"boards": [CASE["boards"][0], []]}, {"boards": [[], []]}]
        output = io.StringIO()
        with patch("sys.stdin", io.StringIO(json.dumps(cases))), patch("sys.stdout", output):
            main(["-", "--iterations", "1", "--stage", "4", "--no-domain-randomization"])
        win, draw = json.loads(output.getvalue())
        self.assertEqual(win["win_rate"], 1)
        self.assertEqual(win["first_attack_targets"]["0:0"], {"no_attack": 1})
        self.assertEqual(draw["counts"]["draw"], 1)
        self.assertEqual(draw["win_rate"], 0)
        self.assertEqual(draw["half_draw_score"], .5)
        self.assertEqual(draw["settings"]["stage"], 4)
        self.assertFalse(draw["settings"]["domain_randomization"])

    def test_wilson_bounds(self):
        self.assertAlmostEqual(wilson(0, 200)[1], .018845, places=5)
        self.assertAlmostEqual(wilson(200, 200)[0], 1 - wilson(0, 200)[1])
        self.assertIsNone(wilson(0, 0))

    def test_invalid_inputs(self):
        for data in ([], {}, {"boards": [[], []], "stgae": 2}):
            with self.assertRaises(ValueError):
                run(data)
        with self.assertRaises(ValueError):
            run(CASE, iterations=0)
