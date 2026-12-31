"""Train a TFT policy from demonstrations or continue with a DAgger expert."""
import argparse
from datetime import datetime, timedelta
from hashlib import sha256
from importlib import import_module
import json
import math
import os
from pathlib import Path
import select
import signal
import sys
from time import monotonic

import torch

from .dagger import rollout
from .data import save_episode
from .train import DEFAULT_BATCH_SIZE, DEFAULT_STEPS, Policy, cursor, fit, restore, save_checkpoint


class Controls:
    """Only flag signals. Torch writes and optimizer steps must finish uninterrupted."""
    def __init__(self):
        self.stop = self.save = self.status = False
        self.pending = b''
        self.stdin = sys.stdin

    def interrupt(self, *_):
        self.stop = True

    def poll(self):
        if self.stdin is None:
            return
        try:
            if not select.select([self.stdin], [], [], 0)[0]:
                return
            chunk = os.read(self.stdin.fileno(), 4096)
        except (OSError, ValueError, TypeError):
            self.stdin = None
            return
        if not chunk:
            self.stdin = None
            chunk = b'\n'
        lines = (self.pending + chunk).split(b'\n')
        self.pending = lines.pop()
        for line in lines:
            command = line.strip().lower()
            if command in (b'stop', b'save', b'status'):
                setattr(self, command.decode(), True)
            elif command:
                print('Commands: status | save | stop', flush=True)


def fingerprint(path):
    return sha256(path.read_bytes()).hexdigest()


def parse():
    parser = argparse.ArgumentParser(prog='python -m agent', description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''Examples
  python -m agent data/agent/demos --epochs 20 -o data/agent/run1
  python -m agent --resume data/agent/run1

During training type status, save or stop and press Enter. Ctrl-C also saves and exits.''')
    parser.add_argument('episodes', nargs='*', type=Path, help='episode NPZ files or folders')
    parser.add_argument('-o', '--output', type=Path, help='checkpoint file or run folder (latest.pt)')
    parser.add_argument('-r', '--resume', type=Path, help='resume the exact training cursor from a file or folder')
    parser.add_argument('--init', type=Path, help='start a new run from existing policy weights')
    parser.add_argument('--device', choices=('auto', 'cpu', 'mps', 'cuda'), default='auto', help='training device (default auto)')
    parser.add_argument('--epochs', type=int, help='total epochs per round, including completed epochs (default 1)')
    parser.add_argument('--batch-size', type=int, help=f'episodes per batch (default {DEFAULT_BATCH_SIZE})')
    parser.add_argument('--steps', type=int, help=f'decisions per recurrent chunk (default {DEFAULT_STEPS})')
    parser.add_argument('--activation-checkpointing', action=argparse.BooleanOptionalAction,
                        help='recompute board layers during backward to save memory (default on)')
    parser.add_argument('--lr', type=float, help='AdamW learning rate (default 0.0003)')
    parser.add_argument('--seed', type=int, help='shuffle and rollout seed (default 0)')
    parser.add_argument('--log-every', type=int, default=10, help='updates between stats (default 10)')
    parser.add_argument('--save-every', type=int, default=100, help='updates between checkpoints (default 100)')
    parser.add_argument('--save-seconds', type=int, default=300, help='checkpoint interval in seconds (default 300)')
    group = parser.add_argument_group('DAgger')
    group.add_argument('--expert', help='importable module:function accepting obs and returning a Gym ID')
    group.add_argument('--betas', nargs='+', type=float, help='teacher probabilities per round (default 0.5 0.25 0)')
    group.add_argument('--games', type=int, help='games per round (default 1)')
    group.add_argument('--explore', type=float, help='probability of exploring a legal action on learner turns (default 0)')
    group.add_argument('--ordered-planning', type=int, choices=(1, 2), metavar='{1,2}',
                       help='use shop, position and item stages with this many moves per champion per round')
    args = parser.parse_args()
    if args.resume and (args.init or args.episodes):
        parser.error('--resume reuses the saved episodes. Use --init for a new dataset.')
    if not args.resume and not args.expert and not args.episodes:
        parser.error('Provide demonstrations, --expert, or --resume')
    if not args.expert and (args.games is not None or args.betas):
        parser.error('--games and --betas require --expert')
    for name in ('epochs', 'batch_size', 'steps', 'lr', 'games', 'log_every', 'save_every', 'save_seconds'):
        value = getattr(args, name)
        if value is not None and (value <= 0 or not math.isfinite(value)):
            parser.error(f'{name} must be positive')
    if args.ordered_planning is not None and not args.expert:
        parser.error('--ordered-planning requires --expert')
    if args.explore is not None and (not args.expert or not 0 <= args.explore <= 1):
        parser.error('--explore requires --expert and a probability in [0,1]')
    if args.betas and any(not 0 <= b <= 1 for b in args.betas):
        parser.error('betas must be between 0 and 1')
    if args.device == 'auto':
        args.device = 'cuda' if torch.cuda.is_available() else 'mps' if torch.backends.mps.is_available() else 'cpu'
    return args


def checkpoint(path):
    return path / 'latest.pt' if path.is_dir() or not path.suffix else path


def setup(args):
    source = checkpoint(args.resume) if args.resume else None
    output = checkpoint(args.output) if args.output else source
    if output is None:
        output = Path('data/agent') / datetime.now().strftime('%Y%m%d-%H%M%S-%f') / 'latest.pt'
    if output.exists() and (not source or output.resolve() != source.resolve()):
        raise ValueError(f'{output} already exists. Use --resume or choose another output.')
    if source:
        model, opt, run = restore(source, args.device, with_run=True)
        if not run:
            raise ValueError('No training cursor. Use --init and supply demonstrations.')
        for key, value in run['options'].items():
            if key in ('batch_size', 'steps', 'activation_checkpointing'):
                continue
            if getattr(args, key) not in (None, value):
                raise ValueError(f'Cannot change {key} on resume. Use --init instead.')
        if args.epochs is not None:
            if run['options']['expert'] or args.epochs < run['epochs']:
                if args.epochs != run['epochs']:
                    raise ValueError('Only BC runs can extend the epoch target')
            run['epochs'] = args.epochs
        for name, digest in run['files'].items():
            if fingerprint(Path(name)) != digest:
                raise ValueError(f'Demonstration changed: {name}')
        torch.set_rng_state(run['rng'])
    else:
        files = {}
        for entry in args.episodes:
            paths = sorted(entry.glob('*.npz')) if entry.is_dir() else [entry]
            if not paths:
                raise ValueError(f'No demonstrations in {entry}')
            for path in paths:
                files[str(path.resolve())] = fingerprint(path)
        options = dict(seed=args.seed or 0,
                       lr=args.lr or 3e-4, expert=args.expert, games=args.games or 1,
                       betas=args.betas or [.5, .25, 0.], explore=args.explore or 0.,
                       ordered_planning=args.ordered_planning)
        torch.manual_seed(options['seed'])
        model = restore(checkpoint(args.init), args.device)[0] if args.init else Policy().to(args.device)
        opt = torch.optim.AdamW(model.parameters(), lr=options['lr'])
        run = dict(files=files, options=options, epochs=args.epochs or 1, pos=cursor(),
                   updates=0, decisions=0, elapsed=0., round=0, game=0, last={})
    cfg = run['options']
    # Old checkpoints predate configurable activation checkpointing. Migrate
    # those runs to the memory-saving defaults, then retain explicit overrides.
    legacy = 'activation_checkpointing' not in cfg
    for key, default in [('batch_size', DEFAULT_BATCH_SIZE), ('steps', DEFAULT_STEPS),
                         ('activation_checkpointing', True)]:
        override = getattr(args, key)
        if override is not None or legacy:
            cfg[key] = default if override is None else override
    model.activation_checkpointing = cfg['activation_checkpointing']
    return output, model, opt, run


class Monitor:
    def __init__(self, args, controls, output, model, opt, run):
        self.args, self.controls, self.output = args, controls, output
        self.model, self.opt, self.run = model, opt, run
        self.start = self.saved = monotonic()
        self.elapsed = run['elapsed']
        self.base = run['decisions']
        output.parent.mkdir(parents=True, exist_ok=True)
        self.log = output.with_suffix('.metrics.jsonl')
        self.last_log = -1

    def save(self, reason):
        self.run.update(elapsed=self.elapsed + monotonic() - self.start,
                        rng=torch.get_rng_state(), status=reason)
        save_checkpoint(self.output, self.model, self.opt, self.run)
        self.saved = monotonic()
        self.controls.save = False
        print(f"Saved {self.output} | update {self.run['updates']} | {reason}", flush=True)

    def report(self):
        run = self.run
        dt = monotonic() - self.start
        rate = (run['decisions'] - self.base) / max(dt, .001)
        m = run['last']
        stats = (f"epoch {m['epoch']}/{run['epochs']} | batch {m['batch']}/{m['batches']} | "
                 f"loss {m['nll']:.4f} | accuracy {m['accuracy']:.1%} | grad {m['grad_norm']:.3g} | "
                 if m else '')
        print(f"update {run['updates']} | {stats}lr {self.opt.param_groups[0]['lr']:.3g} | "
              f"{run['decisions']:,} decisions | {rate:.1f}/s | "
              f"elapsed {timedelta(seconds=int(self.elapsed + dt))}", flush=True)
        if self.last_log != run['updates']:
            record = dict(update=run['updates'], round=run['round']+1, elapsed=self.elapsed+dt,
                          decisions_total=run['decisions'], rate=rate, lr=self.opt.param_groups[0]['lr'], **m)
            with self.log.open('a') as f:
                print(json.dumps(record), file=f)
            self.last_log = run['updates']
        self.controls.status = False

    def step(self, metrics):
        run = self.run
        run.update(last=metrics, decisions=run['decisions'] + metrics['chunk'], updates=run['updates']+1)
        self.controls.poll()
        if (run['updates'] == 1 or run['updates'] % self.args.log_every == 0 or
                metrics['end_epoch'] or self.controls.status or self.controls.stop):
            self.report()
        if not self.controls.stop and (self.controls.save or metrics['end_epoch'] or
                run['updates'] % self.args.save_every == 0 or monotonic()-self.saved >= self.args.save_seconds):
            self.save('training')
        return self.controls.stop

    def decision(self, n, matches):
        self.controls.poll()
        if n == 1 or n % self.args.log_every == 0 or self.controls.status:
            print(f"DAgger | decisions {n} | teacher agreement {matches/n:.1%}", flush=True)
            self.controls.status = False
        if self.controls.save or monotonic()-self.saved >= self.args.save_seconds:
            self.save('collecting')
        return self.controls.stop


def train(monitor):
    run, control = monitor.run, monitor.controls
    cfg = run['options']
    model = monitor.model
    print(f"{'DAgger' if cfg['expert'] else 'BC'} | {monitor.args.device} | "
          f"{sum(p.numel() for p in model.parameters()):,} parameters | {len(run['files'])} episodes | "
          f"update {run['updates']} | target {run['epochs']} epochs\n"
          f"batch size {cfg['batch_size']} | steps {cfg['steps']} | activation checkpointing {cfg['activation_checkpointing']}\n"
          f"Checkpoint {monitor.output}\nCommands: status | save | stop | Ctrl-C", flush=True)
    if cfg['expert']:
        from env.game.gym import TFTEnv
        module, name = cfg['expert'].split(':')
        expert = getattr(import_module(module), name)
        if cfg.get('ordered_planning'):
            from .planning import OrderedPlanningEnv
            env = OrderedPlanningEnv(moves_per_unit=cfg['ordered_planning'], domain_randomization=False)
        else:
            env = TFTEnv(domain_randomization=False)
    try:
        control.poll()
        while not control.stop:
            r = run['round']
            if cfg['expert']:
                if r >= len(cfg['betas']):
                    break
                while run['game'] < cfg['games']:
                    seed = cfg['seed'] + r*cfg['games'] + run['game']
                    beta = cfg['betas'][r]
                    print(f"round {r+1}/{len(cfg['betas'])} | game {run['game']+1}/{cfg['games']} | beta {beta}", flush=True)
                    data = rollout(env, model, expert, beta=beta, seed=seed,
                                   explore=cfg.get('explore', 0.), on_decision=monitor.decision)
                    if data is None:
                        return
                    folder = monitor.output.parent / (monitor.output.stem + '-episodes')
                    folder.mkdir(parents=True, exist_ok=True)
                    path = folder / f"round-{r}-seed-{seed}-{datetime.now():%Y%m%d%H%M%S%f}.npz"
                    save_episode(path, data)
                    run['files'][str(path.resolve())] = fingerprint(path)
                    run['game'] += 1
                    monitor.save('episode complete')
                    if control.stop:
                        return
            fit(model, monitor.opt, run['files'].keys(), epochs=run['epochs'],
                batch_size=cfg['batch_size'], steps=cfg['steps'], seed=cfg['seed']+r,
                progress=run['pos'], after_step=monitor.step)
            if control.stop or not cfg['expert']:
                break
            run.update(round=r+1, game=0, pos=cursor())
    finally:
        if cfg['expert']:
            env.close()


def main():
    args = parse()
    control = Controls()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, control.interrupt)
    try:
        monitor = Monitor(args, control, *setup(args))
        train(monitor)
        monitor.save('stopped' if control.stop else 'complete')
    except (ValueError, OSError, ImportError, AttributeError) as exc:
        raise SystemExit(f'Training error: {exc}') from exc
    if monitor.run['last'] and monitor.last_log != monitor.run['updates']:
        monitor.report()


if __name__ == '__main__':
    main()
