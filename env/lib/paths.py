"""Locations for simulator code, shared rule data, and training datasets."""
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parent
DATA = PROJECT / 'data'
ASSETS = DATA / 'rules'
TRAINING = PROJECT / 'training'


def data_file(path):
    path = Path(path)
    if path.name.endswith('.data.json'):
        return path
    return path.with_suffix('.data.json') if path.suffix == '.json' else path.with_name(path.name + '.data.json')
