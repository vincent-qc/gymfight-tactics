"""Scores on observed fields only. Preserve the existing replay loss alongside them."""
from collections import Counter
from math import log2
from statistics import mean

from env.lib.hex import distance
from training.compare import compare


def brier(samples, target):
    """Multiclass Brier score, including unpredicted target classes."""
    p = Counter(samples)
    return 1 - 2 * p[target] / len(samples) + sum((n / len(samples))**2 for n in p.values())


def crps(samples, target):
    x = sorted(samples)
    n = len(x)
    spread = sum((2 * i + 1 - n) * v for i, v in enumerate(x)) / n**2
    return mean(abs(v - target) for v in x) - spread


def observed_winner(case):
    final = case['snapshots'][-1]
    actors = final.get('units', [])
    if not final.get('terminal') or not actors or any(not isinstance(u.get('alive'), bool) for u in actors):
        return None
    ids = {case.get('unit_map', {}).get(u['id'], u['id']): u['alive'] for u in actors}
    if not all(f'{t}:{i}' in ids for t, board in enumerate(case['boards']) for i in range(len(board))):
        return None
    teams = {uid.split(':')[0] for uid, alive in ids.items() if alive}
    return int(next(iter(teams))) if len(teams) == 1 and teams <= {'0', '1'} else None


def ending(case, replay):
    """Joint board agreement at resolution, independent of the recorded duration."""
    final = case['snapshots'][-1]
    units = final.get('units', [])
    if not final.get('terminal') or not units or any(not isinstance(u.get('alive'), bool) for u in units):
        return None
    expected = {case.get('unit_map', {}).get(u['id'], u['id']): u for u in units}
    if len(expected) != len(units) or any(f'{team}:{i}' not in expected
            for team, board in enumerate(case['boards']) for i in range(len(board))):
        return None
    actual = {u['id']: u for u in replay['snapshots'][-1]['units']}
    wanted = {k for k, u in expected.items() if u['alive']}
    alive = {k for k, u in actual.items() if u['alive']}
    # Actor IDs distinguish duplicate copies. Also check known champion identities.
    matched = {k for k in wanted & alive if expected[k].get('champion') in (None, actual[k].get('champion'))}
    same = wanted == alive == matched
    errors = []
    for key in sorted(wanted):
        pos = expected[key].get('position')
        if pos is not None:
            errors.append(min(distance(actual[key]['position'], pos) / 4, 1.) if key in matched else 1.)
    exact = same and not any(errors)
    overlap = len(matched) / len(wanted | alive) if wanted or alive else 1.
    loss = .40 * (not exact) + .25 * (not same) + .25 * (1 - overlap) + .10 * (mean(errors) if errors else 0.)
    if replay.get('truncated'):
        loss, exact, same = 1., False, False
    return {'ending': loss, 'exact_board': int(exact), 'exact_survivors': int(same),
            'survivor_errors': len(wanted) + len(alive) - 2 * len(matched),
            'missing': sorted(wanted - matched), 'extra': sorted(alive - matched),
            'known_hexes': len(errors), 'wrong_hexes': sum(e > 0 for e in errors),
            'truncated': bool(replay.get('truncated'))}


ENDING_KEYS = ('ending', 'exact_board', 'exact_survivors', 'survivor_errors')


def score(case, replays):
    runs, winners, endings = [], [], []
    for replay in replays:
        runs.append(compare(replay, case, tolerance=case.get('config', {}).get('dt', .05) + 1e-8))
        winners.append(replay['winner'])
        endings.append(ending(case, replay))
    metrics = {}
    for rows in zip(*(r['comparisons'] for r in runs)):
        row = rows[0]
        field, target = row['field'], row['reference']
        if row['t'] == 0:
            continue
        samples = [r['simulation'] for r in rows]
        if field == 'alive':
            # Binary Brier, missing actors count as a separate outcome.
            loss = brier(samples, target) / 2
        elif field == 'position':
            loss = brier([tuple(x) if x is not None else None for x in samples], tuple(target))
        elif field in ('hp', 'mana', 'shield', 'count') and not isinstance(target, dict):
            scale = {'hp': 100, 'shield': 100, 'mana': 10, 'count': 1}[field]
            loss = (crps(samples, target) / scale if None not in samples
                    else mean(r['loss'] for r in rows))
        else:
            # Censored intervals and partial inventories retain comparator semantics.
            loss = mean(r['loss'] for r in rows)
        metrics.setdefault(field, []).append(loss)
    if not metrics:
        raise ValueError('Need observed post-start fields')
    first = [r['first_mismatch'] for r in runs]
    winner = observed_winner(case)
    return {
        'endings': endings,
        **{k: mean(e[k] for e in endings) if all(endings) else None for k in ENDING_KEYS},
        'loss': mean(r['loss'] for r in runs),
        'distribution': mean(x for values in metrics.values() for x in values),
        'by_field': {k: mean(v) for k, v in metrics.items()},
        'winner_brier': brier(winners, winner) if winner is not None else None,
        'winner_accuracy': winners.count(winner) / len(winners) if winner is not None else None,
        'first_mismatch': first, 'winners': winners,
        'mismatches': sum(r['mismatches'] for r in runs),
    }


def disagreement(predictions):
    """Mean Jensen-Shannon divergence of empirical per-actor opening positions."""
    def entropy(values):
        return -sum((n / len(values)) * log2(n / len(values)) for n in Counter(values).values())

    scores = []
    for actor in predictions[0]:
        samples = [[tuple(pos) for pos in model[actor]] for model in predictions]
        scores.append(entropy([x for group in samples for x in group]) - mean(map(entropy, samples)))
    return mean(scores)


def summarize(rows):
    summary = {}
    for key in ('loss', 'distribution', 'winner_brier', 'winner_accuracy'):
        values = [r[key] for r in rows.values() if r[key] is not None]
        summary[key] = mean(values) if values else None
    for key in ENDING_KEYS:
        values = [r[key] for r in rows.values() if r.get(key) is not None]
        if values:
            summary[key] = mean(values)
    summary['winner_fights'] = sum(r['winner_brier'] is not None for r in rows.values())
    summary['mismatches'] = sum(r['mismatches'] for r in rows.values())
    return summary


def comparison(baseline, candidate):
    """Surface regressions even when aggregate loss improves."""
    result = {'before': summarize(baseline), 'after': summarize(candidate)}
    for key in ('loss', 'distribution', 'winner_brier', 'ending'):
        deltas = {k: candidate[k][key] - r[key] for k, r in baseline.items() if r.get(key) is not None}
        result[key] = {'improved': [k for k, d in deltas.items() if d < -1e-9],
                       'regressed': [k for k, d in deltas.items() if d > 1e-9]}
    return result
