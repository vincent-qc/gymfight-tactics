"""Warm-start from historical training evidence without importing validation scores."""
from training.repair.models import Model
from training.runner import digest, read


def previous(path, selected, env_sha, objective, beam):
    if not path:
        return []
    index = read(path / 'training-index.data.json')
    if index['env_sha256'] != env_sha:
        raise ValueError('Prior uses a different simulator')
    if not index['cases'] or any(k not in selected or digest(selected[k]) != sha
                                 for k, sha in index['cases'].items()):
        raise ValueError('All prior training fights must be selected unchanged and counted in this budget')
    rows = read(path / 'ledger.data.json')
    best = {}
    for entry in rows:
        if set(entry['rows']) != set(index['cases']):
            raise ValueError('Prior ledger does not match training index')
        if 'champion' in entry['model'] or 'edits' in entry['model']:
            raise ValueError('Local or joint trials cannot seed shared movement hypotheses')
        m = Model(**entry['model'])
        value = sum(r[objective] for r in entry['rows'].values())
        if m.structure() not in best or value < best[m.structure()][0]:
            best[m.structure()] = value, m
    return [m for _, m in sorted(best.values(), key=lambda kv: kv[0]) if m != Model()][:beam]
