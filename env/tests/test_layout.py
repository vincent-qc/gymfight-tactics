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
        receipt = DATA / 'evidence/retired_media.data.json'
        retired = {x['path']: x for x in json.loads(receipt.read_text())['files']} if receipt.exists() else {}
        for path, case in load_cases([DATA / 'cases']):
            self.assertEqual(path.name, case['id'] + '.data.json')
            self.assertEqual(case['source']['path_root'], 'project')
            self.assertTrue(case['source']['local_video'].startswith('data/videos/'))
            video = case['source']['local_video']
            if not (PROJECT / video).is_file():
                self.assertEqual(retired[video]['sha256'], case['source']['original_media_sha256'])
                self.assertTrue(case['source']['uri'].startswith('https://'))
        manifest = json.loads((DATA / 'evidence/manifest.data.json').read_text())
        self.assertEqual(manifest['path_root'], 'project')
        for entry in manifest['files']:
            path = PROJECT / entry['path']
            if entry['path'].startswith('data/videos/') and not path.exists():
                self.assertEqual(retired[entry['path']]['bytes'], entry['bytes'])
                self.assertEqual(retired[entry['path']]['sha256'], entry['sha256'])
                continue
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
