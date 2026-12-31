"""Run from the project root: python3 -m unittest env.tests.test_viewer"""
import json
import unittest
from unittest.mock import patch
from visualizer import server


class ServerCheck(unittest.TestCase):
    def test_catalog_and_actual_combat(self):
        data = server.catalog()
        self.assertIn('DA_Sett19', data['champions'])
        self.assertIn('DA_Braum19', data['champions'])
        boards = [[{'champion': 'DA_Sett19', 'position': [0, 3]}],
                  [{'champion': 'DA_Braum19', 'position': [0, 3]}]]
        result = server.run_combat({'boards': boards, 'seed': 0})
        self.assertIn(result['winner'], (0, 1, None))
        self.assertGreater(len(result['snapshots']), 1)
        self.assertEqual(result['snapshots'][0]['t'], 0)
        self.assertEqual(result, server.run_combat({'boards': boards, 'seed': 0}))
        json.dumps(result)

    def test_catalog_uses_runtime_values_and_local_portraits(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as tmp, patch.object(server, 'ROOT', Path(tmp)):
            icons = Path(tmp) / 'portraits'
            icons.mkdir()
            for name in ('DA_Sett19.webp', 'unknown.png', 'DA_Annie19.html'):
                (icons / name).touch()
            catalog = server.catalog()
            self.assertEqual(catalog['portraits'], {'DA_Sett19': '/portraits/DA_Sett19.webp'})
            self.assertEqual(catalog['champions']['DA_Varus19']['base_stats']['max_mana'], 65)
            self.assertTrue(catalog['patch'].startswith('19.2'))

    def test_empty_or_invalid_input_never_starts_worker(self):
        with patch.object(server.subprocess,'run') as worker:
            for payload in (None, {}, {'boards': [[], []]}, {'boards': [[], [], []]},
                            {'boards': [[{}], [{}]], 'seed': 'no'}):
                with self.assertRaises(ValueError):
                    server.run_combat(payload)
            worker.assert_not_called()


if __name__ == '__main__':
    unittest.main()
