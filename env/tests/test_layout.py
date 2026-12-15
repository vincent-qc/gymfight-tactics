"""Root-level data layout and structured filename contract."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from env.lib.paths import ROOT, PROJECT, DATA, ASSETS, TRAINING, data_file
from training.runner import STORE, load_cases, save


class LayoutTests(unittest.TestCase):
    def test_current_paths_cases_and_retained_evidence(self):
        self.assertEqual(STORE, DATA)
        self.assertEqual(DATA, PROJECT / 'data')
        self.assertEqual(ASSETS, DATA / 'rules')
        self.assertEqual(TRAINING, PROJECT / 'training')
        self.assertFalse((ROOT / 'training').exists())
        self.assertFalse((ROOT / 'data').exists())
        for path, case in load_cases([DATA / 'cases']):
            self.assertEqual(path.name, case['id'] + '.data.json')
            self.assertEqual(case['source']['path_root'], 'project')
            self.assertTrue(case['source']['local_video'].startswith('data/videos/'))
            self.assertTrue((PROJECT / case['source']['local_video']).is_file())
        manifest = json.loads((DATA / 'evidence/manifest.data.json').read_text())
        self.assertEqual(manifest['path_root'], 'project')
        for entry in manifest['files']:
            path = PROJECT / entry['path']
            self.assertEqual(path.stat().st_size, entry['bytes'])
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), entry['sha256'])

    def test_data_suffix_and_case_discovery(self):
        for name in ('sample', 'sample.json', 'sample.data.json'):
            self.assertEqual(data_file(name), Path('sample.data.json'))
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            save(folder / 'sample.data.json', {'id': 'sample'})
            (folder / 'other.json').write_text('{}')
            cases = load_cases([folder])
            self.assertEqual([case['id'] for _, case in cases], ['sample'])
            with self.assertRaisesRegex(ValueError, '.data.json'):
                save(folder / 'wrong.json', {})
            with self.assertRaisesRegex(ValueError, '.data.json'):
                load_cases([folder / 'other.json'])


if __name__ == '__main__':
    unittest.main()
