"""Score independently annotated fields. Never score unknown labels as correct."""
import argparse
import json
from pathlib import Path

def compare(expected, actual, path=''):
    if isinstance(expected, dict):
        for key, value in expected.items():
            yield from compare(value, actual.get(key) if isinstance(actual,dict) else None,
                               f'{path}/{key}')
    elif expected is not None:
        yield {'path':path, 'expected':expected, 'actual':actual, 'correct':expected==actual}

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('reference', type=Path)
    p.add_argument('prediction', type=Path)
    p.add_argument('--output', type=Path, default=Path('comparison.json'))
    a = p.parse_args()
    reference = json.loads(a.reference.read_text())
    prediction = json.loads(a.prediction.read_text())
    rows = []
    for label in reference['observations']:
        matches = [o for o in prediction['observations'] if o['timestamp']==label['timestamp']]
        if len(matches)!=1:
            raise ValueError('Expected exactly one prediction per reference timestamp')
        rows.extend(compare(label['state'], matches[0]['state'], str(label['timestamp'])))
    report = {'scored_fields':len(rows), 'correct':sum(r['correct'] for r in rows),
              'accuracy':sum(r['correct'] for r in rows)/len(rows) if rows else None,
              'fields':rows,
              'scope':'Annotated non-null fields only. Not a complete world-state accuracy.'}
    a.output.write_text(json.dumps(report,indent=2))
    print(json.dumps({k:v for k,v in report.items() if k!='fields'},indent=2))
