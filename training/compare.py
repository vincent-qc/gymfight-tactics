"""Compare only observed board fields at their recorded combat timestamps."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path

UNIT_FIELDS = {'alive', 'hp', 'mana', 'shield', 'position', 'champion', 'star', 'items'}


def number(value, name, minimum=0):
    if type(value) not in (int, float) or not math.isfinite(value) or value < minimum:
        raise ValueError(f'{name} must be finite and >= {minimum}')
    return value


def bounds(value, name, integer=False):
    values = [value] if not isinstance(value, dict) else [value.get('min'), value.get('max')]
    if isinstance(value, dict) and (set(value) - {'min', 'max'} or all(v is None for v in values)):
        raise ValueError(f'{name}: use a number or min/max bounds')
    for v in values:
        if v is not None:
            number(v, name)
            if integer and type(v) is not int:
                raise ValueError(f'{name} must contain integer counts')
    if len(values) == 2 and all(v is not None for v in values) and values[0] > values[1]:
        raise ValueError(f'{name}: reversed bounds')


def validate_reference(reference):
    if not isinstance(reference, dict):
        raise ValueError('Reference must be an object')
    snapshots = reference.get('snapshots')
    if not isinstance(snapshots, list) or not 1 <= len(snapshots) <= 256:
        raise ValueError('Use 1..256 observed snapshots')
    previous = -1
    for frame in snapshots:
        if not isinstance(frame, dict):
            raise ValueError('Observed snapshots must be objects')
        t = number(frame.get('t'), 'snapshot time')
        if t <= previous or t > 45:
            raise ValueError('Snapshot times must increase and lie in 0..45 seconds')
        previous = t
        labels = 0
        units = frame.get('units', [])
        if not isinstance(units, list):
            raise ValueError('Snapshot units must be a list')
        seen = set()
        for unit in units:
            if not isinstance(unit, dict):
                raise ValueError('Observed units must be objects')
            uid = unit.get('id')
            if not isinstance(uid, str) or not uid or uid in seen or set(unit) - UNIT_FIELDS - {'id'}:
                raise ValueError('Observed units need unique IDs and supported board fields')
            seen.add(uid)
            for key, value in unit.items():
                if key == 'id' or value is None:
                    continue
                labels += 1
                if key in ('hp', 'mana', 'shield'):
                    bounds(value, key)
                elif key == 'alive' and type(value) is not bool:
                    raise ValueError('alive must be boolean or null')
                elif key == 'position' and (not isinstance(value, list) or len(value) != 2 or any(type(v) is not int for v in value) or not 0 <= value[0] < 8 or not 0 <= value[1] < 7):
                    raise ValueError('Observed positions use global [row 0..7, column 0..6]')
                elif key == 'champion' and (not isinstance(value, str) or not value):
                    raise ValueError('champion must be a canonical ID')
                elif key == 'star' and (type(value) is not int or value not in (1, 2, 3)):
                    raise ValueError('star must be 1, 2, or 3')
                elif key == 'items' and (not isinstance(value, list) or not all(isinstance(v, str) for v in value)):
                    raise ValueError('items must be a list of IDs')
        teams = frame.get('teams', {})
        if not isinstance(teams, dict) or set(teams) - {'0', '1'}:
            raise ValueError('Observed teams must use keys 0 and 1')
        for team in teams.values():
            if not isinstance(team, dict) or set(team) - {'count', 'champions', 'partial'}:
                raise ValueError('Team observations support count, champions, and partial')
            if team.get('count') is not None:
                bounds(team['count'], 'alive count', integer=True)
                labels += 1
            if team.get('champions') is not None:
                if not isinstance(team['champions'], list) or not all(isinstance(v, str) for v in team['champions']):
                    raise ValueError('champions must be a list of canonical IDs')
                labels += 1
            if 'partial' in team and type(team['partial']) is not bool:
                raise ValueError('partial must be boolean')
        if not labels:
            raise ValueError(f'Snapshot at {t} has no known board fields')


def frame_at(replay, t, tolerance=.051):
    frames = replay['snapshots']
    final = frames[-1]
    if t > final['t'] and not replay.get('truncated', True) and replay.get('resolution') in ('elimination', 'mutual_elimination', 'combat_timeout'):
        return final
    frame = min(frames, key=lambda f: abs(f['t'] - t))
    if abs(frame['t'] - t) > tolerance:
        raise ValueError(f'No aligned simulated snapshot at {t}. A truncated fight cannot predict later states.')
    return frame


def compare(replay, reference, tolerance=.051):
    validate_reference(reference)
    rows = []

    def record(t, scope, field, expected, actual, partial=False):
        if expected is None:
            return
        delta = None
        if actual is None:
            error = 1.
        elif isinstance(expected, dict):
            lo, hi = expected.get('min'), expected.get('max')
            delta = actual - lo if lo is not None and actual < lo else actual - hi if hi is not None and actual > hi else 0.
            error = abs(delta)
        elif field in ('hp', 'mana', 'shield', 'count'):
            delta = actual - expected
            error = abs(delta)
        elif field == 'champions':
            missing = Counter(expected) - Counter(actual)
            extra = Counter() if partial else Counter(actual) - Counter(expected)
            error = sum(missing.values()) + sum(extra.values())
        elif field == 'position':
            def cube(p):
                x = p[1] - (p[0] - (p[0] & 1)) // 2
                return x, -x - p[0], p[0]
            error = max(abs(a - b) for a, b in zip(cube(actual), cube(expected)))
        elif field == 'items':
            error = float(Counter(actual) != Counter(expected))
        else:
            error = float(actual != expected)
        scale = 100 if field in ('hp', 'shield') else 10 if field == 'mana' else 1
        rows.append({'t': t, **scope, 'field': field, 'reference': expected,
                     'simulation': actual, 'delta': delta, 'error': error,
                     'loss': error / scale, 'equal': error == 0})

    mapping = reference.get('unit_map', {})
    for ref in reference['snapshots']:
        frame = frame_at(replay, ref['t'], tolerance)
        actual = {u['id']: u for u in frame['units']}
        for expected in ref.get('units', []):
            uid = mapping.get(expected['id'], expected['id'])
            unit = actual.get(uid, {})
            for key, value in expected.items():
                if key != 'id':
                    record(ref['t'], {'unit': expected['id'], 'simulated_unit': uid}, key, value, unit.get(key))
        for team, expected in ref.get('teams', {}).items():
            living = [u for u in frame['units'] if u['team'] == int(team) and u['alive']]
            record(ref['t'], {'team': int(team)}, 'count', expected.get('count'), len(living))
            champions = [u['champion'] for u in living if not u.get('mechanics', {}).get('kernel', {}).get('summon')]
            record(ref['t'], {'team': int(team)}, 'champions', expected.get('champions'), sorted(champions), expected.get('partial', False))
    errors = [r for r in rows if not r['equal']]
    return {'comparisons': rows, 'mismatches': len(errors), 'first_mismatch': errors[0] if errors else None,
            'loss': sum(r['loss'] for r in rows) / len(rows),
            'scope': 'Only observed board fields. Nulls and unlisted units are unknown. No event or winner loss.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('replay', type=Path)
    parser.add_argument('reference', type=Path)
    parser.add_argument('--output', type=Path, default=Path('differences.data.json'))
    args = parser.parse_args()
    result = compare(json.loads(args.replay.read_text()), json.loads(args.reference.read_text()))
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False))
    print(f"{result['mismatches']} mismatches")


if __name__ == '__main__':
    main()
