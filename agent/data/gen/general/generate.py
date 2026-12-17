"""Screen TFT actions on MLX. Verify shortlisted actions in the simulator before BC."""
import argparse
from multiprocessing import get_context
from pathlib import Path

import numpy as np
from tqdm import tqdm

from matchups import init_worker, DEFAULT_OUTPUT, DEFAULT_RUN, KINDS, features, utility, verify
from env.lib.version import model_manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, default=DEFAULT_RUN, help='use the best ranked ensemble or latest legacy round')
    parser.add_argument('--model', type=Path, help='explicit ensemble.safetensors')
    parser.add_argument('--output', type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument('--boards', type=int, default=100, help='boards attempted, ties may be skipped')
    parser.add_argument('--kind', choices=(*KINDS, 'mixed'), default='mixed')
    parser.add_argument('--candidates', type=int, default=64)
    parser.add_argument('--top-k', type=int, default=3)
    parser.add_argument('--opponents', type=int, default=2)
    parser.add_argument('--seeds', type=int, default=2)
    parser.add_argument('--margin', type=float, default=.001)
    parser.add_argument('--workers', type=int, default=8)
    parser.add_argument('--batch', type=int, default=64, help='boards screened together')
    parser.add_argument('--seed', type=int, default=0)
    args = parser.parse_args()
    if min(args.boards, args.candidates, args.top_k, args.opponents, args.seeds, args.workers, args.batch) < 1:
        parser.error('All budgets must be positive')
    if not 0 <= args.margin <= 1 or args.seed < 0 or args.opponents > 7:
        parser.error('Use --margin 0..1, nonnegative --seed, at most 7 opponents')
    path = args.model
    if path is None and (args.run/'ranking/best.safetensors').exists():
        path = args.run/'ranking/best.safetensors'
    if path is None:
        paths = list(args.run.glob('round-*/ensemble.safetensors'))
        if not paths:
            parser.error('No ensemble found. Run train.py first or set --model.')
        path = max(paths, key=lambda p: int(p.parent.name.split('-')[1]))
    from evaluator import load, predict, mx
    models, info = load(path)
    if model_manifest({})['sha256'] != info['simulator']:
        parser.error('Simulator changed since training. Retrain the evaluator before generating labels.')
    print(f'MLX {mx.default_device()} | {len(models)} members | {path}', flush=True)
    args.output.mkdir(parents=True, exist_ok=True)
    actions = accepted = calls = screened = skipped = 0
    with get_context('spawn').Pool(args.workers, initializer=init_worker) as pool, tqdm(total=args.boards, unit='board') as bar:
        for start in range(0, args.boards, args.batch):
            jobs = []
            for i in range(start, min(start+args.batch, args.boards)):
                seed = 2*(args.seed+i)+1
                kind = KINDS[(args.seed+i)%len(KINDS)] if args.kind == 'mixed' else args.kind
                if (args.output/f'{kind}-{seed}.npz').exists():
                    skipped += 1
                    bar.update()
                else:
                    jobs.append((seed, kind, args.candidates, args.opponents))
            if not jobs:
                continue
            arrays = pool.map(features, jobs)
            x = np.concatenate([a for a, _ in arrays])
            scores = utility(predict(models, x)).mean(axis=0)
            screened += len(x)
            offset = 0
            tasks = []
            for job, (a, opponents) in zip(jobs, arrays):
                means = scores[offset:offset+len(a)].reshape(-1, opponents).mean(axis=1)
                offset += len(a)
                shortlist = (np.argsort(-means[1:])[:args.top_k]+1).tolist()
                tasks.append((job, shortlist, args.seeds, args.output, args.margin))
            for n, combats in pool.imap_unordered(verify, tasks):
                accepted += int(n > 0)
                actions += n
                calls += combats
                bar.set_postfix(accepted=accepted, actions=actions, combats=calls, refresh=False)
                bar.update()
    print(f'{screened} model matchups | {calls} simulator calls | {skipped} existing | '
          f'{accepted} new episodes | {actions} labels in {args.output}')


if __name__ == '__main__':
    main()
