"""Run timestamped board comparisons, then compare a later code edit with --previous."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import shutil
import sys
import uuid

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from env.lib.paths import ROOT
from env.lib.hex import to_global
PROJECT = ROOT.parent
STORE = PROJECT / 'data'
CODE = PROJECT / 'training'


def read(path):
    def invalid(value):
        raise ValueError(f'Invalid JSON number: {value}')
    return json.loads(Path(path).read_text(), parse_constant=invalid)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def comparator_sha256():
    # Geometry is part of the scorer now; changing it must invalidate old scores.
    return digest({name: hashlib.sha256((PROJECT / name).read_bytes()).hexdigest()
                   for name in ('training/compare.py', 'env/lib/hex.py')})


def save(path, value):
    path = Path(path)
    if not path.name.endswith('.data.json'):
        raise ValueError('Data filenames must end in .data.json')
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')
    temporary.replace(path)


def freeze(source, destination):
    from env.lib.version import model_manifest
    manifest = model_manifest({}, source)
    for relative in manifest['files']:
        target = destination / 'env' / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / relative, target)
    for path in CODE.glob('*.py'):
        target = destination / 'training' / path.name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    target = destination / 'data/rules/agents/gaps.data.json'
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source.parent / 'data/rules/agents/gaps.data.json', target)
    if model_manifest({}, destination / 'env') != manifest:
        raise ValueError('Simulator changed during snapshot. Retry the run.')
    return manifest


def load_cases(paths):
    files = sorted({p.resolve() for path in paths for p in (path.glob('*.data.json') if path.is_dir() else [path])})
    if not files or len(files) > 256:
        raise ValueError('Supply 1..256 case files')
    if sum(p.stat().st_size for p in files) > 16 * 1024 * 1024:
        raise ValueError('Combined case JSON exceeds 16 MB')
    cases = []
    ids = set()
    for path in files:
        if not path.name.endswith('.data.json'):
            raise ValueError('Data filenames must end in .data.json')
        if path.stat().st_size > 2 * 1024 * 1024:
            raise ValueError('Case JSON exceeds 2 MB')
        case = read(path)
        if not isinstance(case, dict):
            raise ValueError('Each case must be an object')
        cid = case.get('id')
        if not isinstance(cid, str) or not cid or len(cid) > 100 or not all(c.isalnum() or c in '-_' for c in cid) or cid in ids:
            raise ValueError('Cases need distinct IDs containing letters, numbers, dashes, or underscores')
        ids.add(cid)
        cases.append((path, case))
    return cases


def item_additions(case):
    """Observed inventory gains after combat starts; null inventory stays unknown."""
    from collections import Counter
    previous = {f'{team}:{i}': Counter(u['items'])
                for team, board in enumerate(case.get('boards') or [])
                for i, u in enumerate(board) if u.get('items') is not None}
    mapping = case.get('unit_map', {})
    additions = []
    for frame in case.get('snapshots', []):
        for unit in frame.get('units', []):
            uid = mapping.get(unit['id'], unit['id'])
            if unit.get('items') is None:
                continue
            current = Counter(unit['items'])
            if frame['t'] > 0 and uid in previous:
                gained = list((current - previous[uid]).elements())
                if gained:
                    additions.append({'t': frame['t'], 'unit': uid, 'items': gained})
            previous[uid] = current
    return additions


def readiness(case):
    from training.compare import validate_reference, number
    if case.get('schema_version') not in (1, 2):
        raise ValueError('Use board-snapshot schema_version 1 or 2')
    validate_reference(case)
    if not isinstance(case.get('unit_map', {}), dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in case.get('unit_map', {}).items()):
        raise ValueError('unit_map must map observed IDs to simulator IDs')
    config = case.get('config', {})
    if not isinstance(config, dict) or set(config) - {'stage', 'dt', 'max_time', 'traits', 'item_events'}:
        raise ValueError('Configuration supports stage, dt, max_time, traits and item_events')
    dt = number(config.get('dt', .05), 'dt')
    if not .01 <= dt <= .25 or not 0 < number(config.get('max_time', 45), 'max_time') <= 45:
        raise ValueError('Use dt .01..25 and max_time in (0,45]')
    if type(config.get('traits', True)) is not bool or type(config.get('stage', 2)) is not int or not 1 <= config.get('stage', 2) <= 10:
        raise ValueError('Use boolean traits and integer stage 1..10')
    reasons = []
    source = case.get('source', {})
    if not isinstance(source, dict) or source.get('set') != 19 or source.get('kind') not in ('video', 'synthetic') or not source.get('uri'):
        raise ValueError('Source requires Set19, kind video/synthetic, and URI')
    boards = case.get('boards')
    if isinstance(boards, list) and any(isinstance(b, list) and any(not isinstance(u, dict) for u in b) for b in boards):
        raise ValueError('Starting board units must be objects')
    if not isinstance(boards, list) or len(boards) != 2 or any(not isinstance(b, list) or not b for b in boards):
        reasons.append('Missing two defensible starting boards')
    if isinstance(boards, list) and len(boards) == 2 and all(isinstance(b, list) for b in boards):
        catalog = read(STORE / 'rules/champions.data.json')
        initial = {}
        for team, board in enumerate(boards):
            for index, unit in enumerate(board):
                uid = f'{team}:{index}'
                if not isinstance(unit.get('champion'), str) or unit['champion'] not in catalog:
                    reasons.append(f'{uid}: starting champion must use a canonical catalog ID')
                if unit.get('champion') == 'DA_Neeko19':
                    permanent_ap = unit.get('state', {}).get('permanent_ap_percent')
                    if (type(permanent_ap) not in (int, float) or
                        not math.isfinite(permanent_ap) or permanent_ap < 0):
                        reasons.append(f'{uid}: Neeko requires known state.permanent_ap_percent; unknown is not zero')
                position = unit.get('position')
                if (not isinstance(position, list) or len(position) != 2 or
                    any(type(v) is not int for v in position) or
                    not 0 <= position[0] < 4 or not 0 <= position[1] < 7):
                    reasons.append(f'{uid}: starting position must use local row 0..3, column 0..6')
                else:
                    initial[uid] = list(to_global(team, position))
        mapping = case.get('unit_map', {})
        for frame in case['snapshots']:
            if frame['t'] != 0:
                continue
            for unit in frame.get('units', []):
                uid = mapping.get(unit['id'], unit['id'])
                if uid in initial and unit.get('position') is not None and unit['position'] != initial[uid]:
                    reasons.append(f'{uid}: observed t=0 global position disagrees with starting local position')
    modifiers = case.get('modifiers', {})
    if case.get('comparison', {}).get('eligible') is False:
        reasons.append('Collection explicitly marks this fight ineligible for comparison')
    if not isinstance(modifiers, dict):
        raise ValueError('modifiers must be an object')
    if modifiers.get('reviewed') is not True:
        reasons.append('Both sides need a modifier review')
    if case['schema_version'] == 2:
        from training.collect import augment_reasons
        collection = case.get('collection', {})
        if not isinstance(collection, dict):
            raise ValueError('collection must record interval_seconds')
        number(collection.get('interval_seconds'), 'collection interval_seconds', 1e-6)
        reasons.extend(augment_reasons(case))
        valid_boards = boards if isinstance(boards, list) and len(boards) == 2 and all(isinstance(b, list) for b in boards) else []
        initial = {f'{team}:{i}' for team, board in enumerate(valid_boards) for i, _ in enumerate(board)}
        mapping = case.get('unit_map', {})
        known = set(initial)
        for frame in case['snapshots']:
            observed = {mapping.get(u['id'], u['id']) for u in frame.get('units', [])}
            if not known <= observed:
                reasons.append(f"Snapshot at {frame['t']} lacks tracked units, including dead actors")
            if any('position' not in u for u in frame.get('units', [])):
                reasons.append(f"Snapshot at {frame['t']} needs each unit's position or explicit null")
            known.update(observed)
        final = case['snapshots'][-1]
        if final.get('terminal') is not True or not final.get('units'):
            reasons.append('A terminal board with all tracked units and final/death positions is required')
    elif modifiers.get('combat_augments') is not False:
        reasons.append('Combat augments are present or unresolved')
    if modifiers.get('unmodeled_effects') is not False:
        reasons.append('Other combat effects are present or unresolved')
    if config.get('item_events') and not reasons:
        from training.timed_items import validate
        validate(case)
    elif 'item-added' in case.get('tags', []) or item_additions(case):
        reasons.append('item-added: mid-combat item additions are excluded from training; data retained')
    return reasons


def relevant_gaps(gaps, case, catalog):
    names = {row['name'].lower(): cid for cid, row in catalog.items()}
    champions = {names.get(str(u.get('champion')).lower(), u.get('champion'))
                 for board in case.get('boards') or [] for u in board}
    champions.update(case.get('champions', []))
    return [g for g in gaps if g['status'] == 'open' and ('*' in g['champions'] or champions.intersection(g['champions']))]


def direction(row):
    field = row['field']
    if row['t'] == 0:
        return 'Inspect starting boards and actor mapping before changing a combat rule.'
    if row['simulation'] is None:
        return 'Verify the actor mapping and missing summon or spawn before changing a combat rule.'
    if field in ('count', 'alive', 'hp', 'shield'):
        above = row.get('delta')
        if field == 'alive':
            above = int(bool(row['simulation'])) - int(bool(row['reference']))
        return ('Simulation keeps this side/unit stronger: investigate too much outgoing damage, too little incoming damage, or excess protection through timing, hit selection, or proc behavior. Preserve source stats.'
                if above is not None and above > 0 else
                'Simulation keeps this side/unit weaker: investigate delayed or missing damage, excess incoming damage, or missing protection through timing, hit selection, or proc behavior. Preserve source stats.')
    if field == 'position':
        return 'Inspect movement, displacement, and ability geometry before changing combat values.'
    if field == 'mana':
        return 'Inspect attack/cast timing, mana-lock use, and mana gain rules.'
    return 'Verify actor mapping and input state, then inspect target selection, summons, and proc rules.'


def compare_previous(report, previous):
    if previous.get('method') != report['method'] or previous.get('comparison_sha256') != report['comparison_sha256']:
        raise ValueError('Previous report uses a different board comparator')
    for key in ('dataset_sha256', 'seeds', 'baseline_sha256'):
        if previous.get(key) != report[key]:
            raise ValueError(f'Before/after comparison requires unchanged {key}')
    old = {c['id']: c for c in previous['cases']}
    changes = [{'id': c['id'], 'before': old[c['id']]['loss'], 'after': c['loss'],
                'delta': c['loss'] - old[c['id']]['loss']}
               for c in report['cases'] if c['loss'] is not None and old[c['id']]['loss'] is not None]
    comparable = all(c['status'] == old[c['id']]['status'] for c in report['cases']) and not report['summary']['failed'] and not previous['summary']['failed']
    delta = sum(c['delta'] for c in changes) / len(changes) if changes and comparable else None
    return {'previous_env_sha256': previous['env_sha256'], 'cases': changes,
            'mean_delta': delta, 'regressed_cases': [c['id'] for c in changes if c['delta'] > 1e-9],
            'status': 'not_comparable' if delta is None else 'improved' if delta < -1e-9 else 'regressed' if delta > 1e-9 else 'unchanged',
            'automatically_applied': False}


def run(paths, output, previous=None, seeds=(0, 1, 2), timeout=30, memory_mb=512, note='', source=ROOT, baseline=STORE / 'baseline'):
    from training.compare import number
    from training.constraints import validate_policy
    from env.lib.process import execute
    from env.lib.version import model_manifest
    if not seeds or len(seeds) > 16 or any(type(s) is not int for s in seeds) or len(set(seeds)) != len(seeds):
        raise ValueError('Use 1..16 distinct integer seeds')
    number(timeout, 'timeout', .01)
    number(memory_mb, 'memory budget', 32)
    source, baseline, output = Path(source).resolve(), Path(baseline).resolve(), Path(output).resolve()
    if output.is_relative_to(source):
        raise ValueError('Store comparison reports outside env')
    baseline_manifest = read(baseline / 'manifest.data.json')
    if model_manifest({}, baseline / 'env') != baseline_manifest:
        raise ValueError('Frozen source baseline changed')
    violations = validate_policy(baseline / 'env', source)
    if violations:
        raise ValueError('Fixed source facts changed: ' + '; '.join(violations))
    cases = load_cases([Path(p) for p in paths])
    checks = {case['id']: readiness(case) for _, case in cases}
    report = {'schema_version': 1, 'method': 'board_snapshots', 'created_utc': datetime.now(timezone.utc).isoformat(),
              'note': note, 'seeds': list(seeds), 'baseline_sha256': baseline_manifest['sha256'],
              'dataset_sha256': digest({c['id']: c for _, c in cases}),
              'comparison_sha256': comparator_sha256(),
              'trainer_sha256': digest({name: hashlib.sha256((PROJECT / name).read_bytes()).hexdigest() for name in ('training/runner.py', 'env/lib/process.py', 'training/constraints.py')}),
              'cases': []}
    prior = read(previous) if previous else None
    if prior:
        compare_previous({**report, 'cases': [], 'summary': {'failed': 0}}, prior)
    output.mkdir(parents=True, exist_ok=False)
    manifest = freeze(source, output / 'rules')
    report.update(env_sha256=manifest['sha256'], model_files=manifest['files'])
    gaps = read(source.parent / 'data/rules/agents/gaps.data.json')
    save(output / 'gaps.data.json', gaps)
    save(output / 'cases.data.json', {c['id']: c for _, c in cases})
    catalog = read(source.parent / 'data/rules/champions.data.json')
    for path, case in cases:
        row = {'id': case['id'], 'name': case.get('name', case['id']), 'source': case['source'],
               'case_file': str(path), 'augments': case.get('augments'), 'status': 'blocked' if checks[case['id']] else 'compared',
               'reasons': checks[case['id']], 'loss': None, 'runs': [],
               'candidate_gaps': relevant_gaps(gaps, case, catalog)}
        if not row['reasons']:
            for seed in seeds:
                work = output / digest(case['id'])[:16] / str(seed)
                save(work / 'request.data.json', {'case': case, 'seed': seed})
                execution = execute([sys.executable, '-I', str(output / 'rules/training/runner.py'), '_worker',
                                     str(output / 'rules'), str(work / 'request.data.json'), str(work / 'comparison.data.json')],
                                    output / 'rules', work / 'worker.log', timeout, memory_mb)
                sample = {'seed': seed, 'execution': execution}
                if execution['ok']:
                    sample.update(read(work / 'comparison.data.json'))
                else:
                    row['status'] = 'failed'
                    row['reasons'].append(f"Seed {seed} failed. See {execution['log']}")
                row['runs'].append(sample)
            if row['status'] == 'compared':
                row['loss'] = sum(s['comparison']['loss'] for s in row['runs']) / len(seeds)
        report['cases'].append(row)
    scored = [c for c in report['cases'] if c['loss'] is not None]
    report['summary'] = {'compared': len(scored), 'blocked': sum(c['status'] == 'blocked' for c in report['cases']),
                         'failed': sum(c['status'] == 'failed' for c in report['cases']),
                         'mean_loss': sum(c['loss'] for c in scored) / len(scored) if scored else None,
                         'mismatches': sum(s['comparison']['mismatches'] for c in scored for s in c['runs'])}
    report['status'] = 'failed' if report['summary']['failed'] else 'compared' if scored else 'no_eligible_data'
    if prior:
        report['before_after'] = compare_previous(report, prior)
        report['before_after']['previous_report'] = str(Path(previous).resolve())
        report['before_after']['changed_files'] = sorted(k for k in manifest['files'].keys() | prior['model_files'].keys() if manifest['files'].get(k) != prior['model_files'].get(k))
    save(output / 'report.data.json', report)
    return report


def worker():
    frozen, request, destination = map(Path, sys.argv[2:])
    sys.path.insert(0, str(frozen))
    from env import simulate
    from training.compare import compare
    from training.collect import combat_augments
    from training.runner import direction, read, save
    payload = read(request)
    case = payload['case']
    config = case.get('config', {})
    replay = simulate(case['boards'], **config, seed=payload['seed'], snapshot_interval=config.get('dt', .05), augments=combat_augments(case))
    comparison = compare(replay, case, tolerance=config.get('dt', .05) + 1e-8)
    first = comparison['first_mismatch']
    errors = [{**row, 'investigation': direction(row)} for row in comparison['comparisons'] if not row['equal']]
    previous_t = max((f['t'] for f in case['snapshots'] if first and f['t'] < first['t']), default=0)
    nearby = [e for e in replay['events'] if first and previous_t <= e['t'] <= first['t']][-40:]
    save(destination, {'comparison': comparison, 'errors': errors, 'events_before_first_error': nearby,
                       'winner': replay['winner'], 'duration': replay['duration'], 'replay': str(destination.with_name('replay.data.json'))})
    save(destination.with_name('replay.data.json'), replay)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cases', nargs='*', type=Path, default=[STORE / 'cases'])
    parser.add_argument('--previous', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--seeds', nargs='+', type=int, default=[0, 1, 2])
    parser.add_argument('--timeout', type=float, default=30)
    parser.add_argument('--memory-mb', type=float, default=512)
    parser.add_argument('--note', default='')
    args = parser.parse_args()
    output = args.output or STORE / 'runs' / (uuid.uuid4().hex)
    try:
        report = run(args.cases, output, args.previous, args.seeds, args.timeout, args.memory_mb, args.note)
    except (ValueError, OSError, KeyError, TypeError) as error:
        parser.exit(2, f'{error}\n')
    print(json.dumps({'status': report['status'], **report['summary'], 'report': str(output.resolve() / 'report.data.json'),
                      'before_after': report.get('before_after')}, indent=2))
    return 1 if report['summary']['failed'] else 0


if __name__ == '__main__':
    if sys.argv[1:2] == ['_worker']:
        worker()
    else:
        if __package__ in (None, ''):
            sys.path.insert(0, str(PROJECT))
            from training.runner import main
        raise SystemExit(main())
