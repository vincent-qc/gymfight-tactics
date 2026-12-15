"""Run from the project root: python3 -m unittest env.tests.test_viewer"""
import json
import unittest
from unittest.mock import patch
from env.visualizer import server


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

    def test_history_reads_only_board_training_reports(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);store=root/'data'
            (store/'runs/one').mkdir(parents=True);(store/'cases').mkdir()
            (store/'runs/one/report.data.json').write_text(json.dumps({'status':'compared','summary':{'mean_loss':0},
                'cases':[{'id':'fight','status':'compared','loss':0,'reasons':[],
                          'candidate_gaps':[{'id':'first_effect'}], 'runs':[{'comparison':{'first_mismatch':None}}]}]}))
            (store/'cases/fight.data.json').write_text(json.dumps({'id':'fight','source':{'kind':'synthetic'}}))
            with patch.object(server,'ROOT',root/'env/visualizer'):
                history=server.training_history()
            self.assertEqual(history['records'][0]['summary']['mean_loss'],0)
            self.assertEqual(history['records'][0]['cases'][0]['gaps'],['first_effect'])
            self.assertEqual(history['cases'][0]['id'],'fight')

    def test_empty_or_invalid_input_never_starts_worker(self):
        with patch.object(server.subprocess,'run') as worker:
            for payload in (None, {}, {'boards': [[], []]}, {'boards': [[], [], []]},
                            {'boards': [[{}], [{}]], 'seed': 'no'}):
                with self.assertRaises(ValueError):
                    server.run_combat(payload)
            worker.assert_not_called()


if __name__ == '__main__':
    unittest.main()
