"""Train an MLX combat evaluator on paired, simulator-labeled solo TFT boards."""
import argparse
import json
from multiprocessing import get_context
from pathlib import Path

import numpy as np
from tqdm import tqdm

from matchups import init_worker, DEFAULT_RUN, TRAIN_KINDS, SCHEMA, features, rank_label, utility
from env.lib.version import model_manifest


def collect(pool, jobs, repeats, folder, desc):
    """Cache complete blocks, so interrupted simulation can restart cheaply."""
    folder.mkdir(parents=True, exist_ok=True)
    blocks = []
    with tqdm(total=len(jobs), desc=desc, unit='pair') as bar:
        for start in range(0, len(jobs), 128):
            block = jobs[start:start+128]
            path = folder / f'{start}.npz'
            if path.exists():
                with np.load(path) as f:
                    x, y, w = f['x'], f['y'], f['w']
                bar.update(len(block))
            else:
                rows = []
                for result in pool.imap(rank_label, [(job, repeats) for job in block]):
                    rows.append(result)
                    bar.update()
                xs, ys, ws = zip(*rows)
                x, y, w = np.concatenate(xs), np.concatenate(ys), np.asarray(ws)
                tmp = path.with_suffix('.tmp.npz')
                np.savez_compressed(tmp, x=x, y=y, w=w)
                tmp.replace(path)
            blocks.append((x, y, w))
    return tuple(map(np.concatenate, zip(*blocks)))


def select(pool, models, jobs, n, seed):
    from evaluator import predict
    scores = []
    for start in tqdm(range(0, len(jobs), 256), desc='Screening'):
        x = np.concatenate([x for x, _ in pool.map(features, jobs[start:start+256])])
        u = utility(predict(models, x)).reshape(len(models), -1, 2)
        # Prioritize disagreement over the change, not just over the winner.
        gap = u[:, :, 1]-u[:, :, 0]
        close = np.exp(-np.abs(gap.mean(axis=0))/.05)
        contested = np.clip(1-2*np.abs(u.mean(axis=(0, 2))-.5), 0, 1)
        scores.extend(gap.std(axis=0) + .02*close + .03*contested)
    order = np.argsort(-np.array(scores))
    explore = n//5
    keep = order[:n-explore].tolist()
    keep.extend(np.random.default_rng(seed).choice(order[n-explore:], explore, replace=False))
    return [jobs[i] for i in keep]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pairs', type=int, default=2000, help='initial training pairs (two matchups each)')
    parser.add_argument('--validation', type=int, default=2000, help='held-out pairs')
    parser.add_argument('--rounds', type=int, default=1, help='additional rounds per invocation')
    parser.add_argument('--add', type=int, default=2500, help='pairs added per round')
    parser.add_argument('--pool-factor', type=int, default=5)
    parser.add_argument('--seeds', type=int, default=3, help='combat repeats per matchup')
    parser.add_argument('--epochs', type=int, default=20)
    parser.add_argument('--patience', type=int, default=4)
    parser.add_argument('--target-pairs', type=int, default=25000, help='stop adding labels at this size')
    parser.add_argument('--members', type=int, default=3)
    parser.add_argument('--batch', type=int, default=128)
    parser.add_argument('--workers', type=int, default=8)
    parser.add_argument('--seed', type=int, default=0)
    parser.add_argument('--run', type=Path, default=DEFAULT_RUN)
    args = parser.parse_args()
    if min(args.seed, args.rounds) < 0 or min(args.pairs, args.validation, args.add, args.pool_factor,
            args.patience, args.target_pairs, args.seeds, args.epochs, args.members, args.batch, args.workers) < 1:
        parser.error('Use positive sizes and nonnegative seed/rounds')
    if args.rounds and args.members < 2:
        parser.error('Disagreement sampling needs at least two members or --rounds 0')
    from evaluator import Evaluator, evaluate, fit, load, mx, ranking, save
    root = args.run/'ranking'
    root.mkdir(parents=True, exist_ok=True)
    settings = dict(schema=SCHEMA, simulator=model_manifest({})['sha256'], seed=args.seed,
                    members=args.members, validation=args.validation, seeds=args.seeds)
    legacy = sorted(args.run.glob('round-*/ensemble.safetensors'),
                    key=lambda path: int(path.parent.name.split('-')[1]))
    if legacy:
        old = json.loads((args.run/'config.json').read_text())
        if any(old[k] != settings[k] for k in ('members', 'schema', 'simulator')):
            parser.error('Legacy simulator, vocabulary or ensemble size changed. Use a separate --run.')
    settings['legacy'] = [p.parent.name for p in legacy]
    manifest = root/'config.json'
    if manifest.exists() and json.loads(manifest.read_text()) != settings:
        parser.error('Keep seed, validation, seeds, members, simulator and legacy data fixed or choose another --run.')
    write_json(manifest, settings)
    print(f'MLX {mx.default_device()} | {args.workers} workers | {args.seeds} seeds per new pair', flush=True)

    def jobs(start, n):
        return [(2*(args.seed+i), TRAIN_KINDS[i%len(TRAIN_KINDS)], 1, 1) for i in range(start, start+n)]

    data = []
    for path in legacy:
        folder = path.parent
        count = len(json.loads((folder/'jobs.json').read_text()))
        for start in range(0, count, 128):
            with np.load(folder/f'{start}.npz') as f:
                x, y = f['x'], f['y']
                data.append((x, y, np.full(len(x)//2, min(1., old['seeds']/args.seeds), np.float32)))
    completed = sorted(root.glob('round-*/ensemble.safetensors'),
                       key=lambda path: int(path.parent.name.split('-')[1]))
    latest = (legacy + completed)[-1] if legacy or completed else None
    models = None
    if latest:
        print(f'Continuing from {latest}', flush=True)
        models, _ = load(latest)
    with get_context('spawn').Pool(args.workers, initializer=init_worker) as pool:
        val = collect(pool, jobs(10**8, args.validation), args.seeds, root/'validation', 'Validation')[:2]
        best_path = root/'best.safetensors'
        best = (-2., -2.)
        if best_path.exists():
            _, meta = load(best_path)
            best = ranking(meta['validation'])
        else:
            # Re-score legacy checkpoints on exactly the new validation panel.
            for path in legacy:
                baseline, meta = load(path)
                metrics = evaluate(baseline, *val)
                if ranking(metrics) > best:
                    best = ranking(metrics)
                    save(best_path, baseline, dict(meta, validation=metrics, source=str(path)))
        start_id = 2*10**8
        first = len(completed)
        rounds = max(1, args.rounds + int(latest is None))
        for r in range(first + rounds):
            folder = root/f'round-{r}'
            folder.mkdir(exist_ok=True)
            selection = folder/'jobs.json'
            if selection.exists():
                plan = json.loads(selection.read_text())
            else:
                size = sum(len(block[2]) for block in data)
                budget = args.pairs if models is None else args.add if args.rounds else 0
                n = min(budget, max(0, args.target_pairs-size))
                candidates = jobs(start_id, n*(args.pool_factor if models else 1))
                chosen = select(pool, models, candidates, n, args.seed+r) if models and n else candidates
                plan = dict(jobs=chosen, next_id=start_id+len(candidates))
                write_json(selection, plan)
            start_id = plan['next_id']
            if plan['jobs']:
                data.append(collect(pool, plan['jobs'], args.seeds, folder, f'Round {r}'))
            if r < first:
                continue
            arrays = tuple(map(np.concatenate, zip(*data)))
            checkpoint = folder/'latest.safetensors'
            if checkpoint.exists():
                models, info = load(checkpoint)
                print(f"Resuming round {r} after epoch {info['epoch']}", flush=True)
            else:
                if models is None:
                    mx.random.seed(args.seed)
                    models = [Evaluator() for _ in range(args.members)]
                metrics = evaluate(models, *val)
                info = dict(round=r, epoch=0, stale=0, local_best=ranking(metrics),
                            matchups=len(arrays[0]), simulator=settings['simulator'])
            print(f"Round {r} | {len(arrays[2])} training pairs | {args.validation} validation pairs", flush=True)
            best = fit(models, arrays, val, args, folder, info, best, checkpoint.exists())
            print(json.dumps(info, indent=2), flush=True)
            print(f'Best validation rank {best[0]:.4f} | {best_path}', flush=True)


def write_json(path, value):
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(value))
    temp.replace(path)


if __name__ == '__main__':
    main()
