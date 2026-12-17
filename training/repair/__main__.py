"""Search unresolved combat mechanics together, then replay on separate development data."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import tempfile
import time

from training.repair.joint import Joint
from training.repair.local import focus
from training.repair.panel import load
from training.repair.replay import Lab
from training.repair.prior import previous
from training.repair.scores import comparison, summarize
from training.repair.search import Search, paired, select
from training.runner import ROOT, comparator_sha256, digest, save


def experiment(args):
    started = time.monotonic()
    train, dev = load(args.cases, args.validation, args.timing)
    if args.output.resolve().is_relative_to(ROOT):
        raise ValueError('Keep experimental artifacts outside env')
    if args.resume_from and (args.method != 'joint' or not (args.resume_from / 'checkpoints').is_dir()):
        raise ValueError('Supply an existing joint run with checkpoints')
    if args.method == 'joint' and args.champion:
        train = {k: c for k, c in train.items()
                 if any(u['champion'] == args.champion for b in c['boards'] for u in b)}
        if not train:
            raise ValueError('Champion missing from training panel')
    if args.budget is None:
        args.budget = len(train) if args.method == 'joint' else 5
    if args.method == 'local':
        args.champion = focus(train, args.champion)
        train = {k: c for k, c in train.items()
                 if any(u['champion'] == args.champion for b in c['boards'] for u in b)}
        args.budget = min(len(train), args.budget)
    elif args.champion and args.method != 'joint':
        raise ValueError('--champion requires --method joint or local')
    if not 1 <= args.budget <= len(train):
        raise ValueError(f'Train budget must be 1..{len(train)} fights')
    if not 2 <= len(set(args.seeds)) == len(args.seeds) <= 16:
        raise ValueError('Use 2..16 distinct paired seeds')
    if args.rounds is None and args.method != 'joint':
        args.rounds = 2
    if min(args.width, args.beam, args.polls) < 1 or (args.rounds is not None and args.rounds < 1):
        raise ValueError('Use positive search settings')
    if (args.agent or args.prior) and args.method not in ('structural', 'gsim', 'full'):
        raise ValueError('Agent and prior require structural search')
    args.output.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        lab = Lab(Path(tmp), args.output, args.seeds, args.champion if args.method == 'local' else None)
        selected, ranking = select(lab, train, args.budget, args.method == 'full', args.selection_seed)
        save(args.output / 'training-index.data.json', {
            'env_sha256': lab.manifest['sha256'], 'cases': {k: digest(v) for k, v in selected.items()}})
        prior = previous(args.prior, selected, lab.manifest['sha256'], args.objective, args.beam)
        search = Joint(lab, selected, args) if args.method == 'joint' else Search(lab, selected, args, prior)
        chosen = search.run()
        # No validation feedback is sent to the proposer or optimizer.
        if args.method == 'joint':
            baseline, candidate = search.finish(chosen, dev)
        else:
            baseline, candidate = [lab.run(m, dev) for m in (search.initial, chosen)]
        save(args.output / 'ledger.data.json', [
            {'model': asdict(m), 'scores': summarize(rows), 'rows': rows,
             'changes': paired(search.baseline, rows)} for m, rows in search.rows.items()])
        save(args.output / 'validation.data.json', {'before': baseline, 'after': candidate,
                                                   'changes': paired(baseline, candidate)})
        save(args.output / 'calls.data.json', lab.calls)
        (args.output / 'candidate.patch').write_text(lab.patch(chosen))
        report = {
            'settings': json.loads(json.dumps(vars(args), default=str)),
            'env_sha256': lab.manifest['sha256'], 'comparator_sha256': comparator_sha256(),
            'repair_sha256': digest({p.name: p.read_text() for p in (lab.work / 'training/repair').glob('*.py')}),
            'train_pool_sha256': digest(train), 'validation_sha256': digest(dev),
            'training_ids': list(selected), 'validation_ids': list(dev), 'opening_disagreement': ranking,
            'selected': asdict(chosen), 'distinct_candidates_including_baseline': len(search.rows),
            'training': comparison(search.baseline, search.rows[chosen]),
            'validation': comparison(baseline, candidate),
            'opening_simulations': sum(c['simulations'] for c in lab.calls if c['opening']),
            'full_simulations': sum(c['simulations'] for c in lab.calls if not c['opening']),
            'tokens': {k: sum(r[k] for r in search.replies) if all(k in r for r in search.replies) else None
                       for k in ('input_tokens', 'output_tokens')},
            **getattr(search, 'details', {}),
            'seconds': time.monotonic() - started, 'status': 'experiment_only',
        }
        save(args.output / 'report.data.json', report)
        return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('cases', type=Path, nargs='+', help='training case files or frozen cases.data.json maps')
    p.add_argument('--validation', nargs='+', required=True, help='development broadcast IDs, e.g. tv_2952394183')
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--method', choices=['joint', 'local', 'frozen', 'numerical', 'structural', 'gsim', 'full'], default='joint')
    p.add_argument('--champion', help='restrict training fights to those containing this canonical ID')
    p.add_argument('--prior', type=Path, help='prior experiment directory for training-only warm starts')
    p.add_argument('--agent', type=Path, help='trusted local JSON stdin/stdout proposer executable')
    p.add_argument('--timing', choices=['early', 'midpoint', 'late'], default='midpoint')
    p.add_argument('--objective', choices=['loss', 'distribution', 'ending'], default='ending')
    p.add_argument('--budget', type=int)
    p.add_argument('--resume-from', type=Path, help='reuse identical joint replay checkpoints from an earlier directory')
    p.add_argument('--jobs', type=int, choices=range(1, 9), default=4)
    p.add_argument('--selection-seed', type=int, default=0)
    p.add_argument('--seeds', nargs='+', type=int, default=[0, 1, 2])
    p.add_argument('--rounds', type=int, help='optional joint search cap (structural methods default to 2)')
    p.add_argument('--width', type=int, default=2)
    p.add_argument('--beam', type=int, default=2)
    p.add_argument('--polls', type=int, default=1)
    args = p.parse_args()
    report = experiment(args)
    keys = ('selected', 'training', 'validation', 'opening_simulations', 'full_simulations', 'seconds')
    result = {k: report[k] for k in keys}
    if args.method == 'joint':
        result.update({k: report[k] for k in ('coverage', 'untested_open_rules', 'unresolved_formulas',
                                               'local_stop', 'remaining', 'shared_approval', 'reused_simulations')})
        result['selected'] = [{k: e[k] for k in ('owner', 'axis', 'value')} for e in report['selected']['edits']]
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
