"""Search every registered coordinate, keeping shared probes outside local selection."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from itertools import count
from queue import Queue
from statistics import mean

from training.repair.hypotheses import Variant, options, owners, roster
from training.repair.replay import Lab
from training.repair.scores import comparison, summarize
from training.runner import STORE, comparator_sha256, digest, read, save
from training.repair.inventory import check


def rank(rows, model, objective):
    if objective != 'ending':
        return (mean(r[objective] for r in rows.values()), len(model.edits))
    if any(r['ending'] is None for r in rows.values()):
        raise ValueError('Need known terminal survival for every training fight')
    return (-sum(r['exact_board'] for r in rows.values()),
            -sum(r['exact_survivors'] for r in rows.values()),
            mean(r['ending'] for r in rows.values()), len(model.edits))


class Batch:
    """An isolated checkout per worker. Reuse a fight only for identical applicable edits."""
    def __init__(self, lab, jobs, resume=None):
        self.lab = lab
        self.labs = [lab]
        for i in range(1, jobs):
            other = Lab(lab.work / f'worker-{i}', lab.output / f'worker-{i}', lab.seeds)
            if other.manifest != lab.manifest:
                raise ValueError('Simulator changed during worker startup')
            self.labs.append(other)
        self.available = Queue()
        for item in self.labs:
            self.available.put(item)
        self.cache = {}
        self.resume = resume
        self.reused = 0
        self.fingerprint = [lab.manifest['sha256'], comparator_sha256(), lab.seeds,
                            digest({str(p.relative_to(lab.work)): p.read_text()
                                    for p in (lab.work / 'training').rglob('*.py')})]

    def run(self, models, cases):
        tasks, indices, scheduled = [], {}, set()
        actors = {cid: owners(c) for cid, c in cases.items()}
        for model in dict.fromkeys(models):
            todo = {}
            for cid, case in cases.items():
                key = (cid, tuple(e for e in model.edits if e.owner == '*' or e.owner in actors[cid]))
                indices[model, cid] = key
                if key not in self.cache and key not in scheduled:
                    todo[cid] = case
                    scheduled.add(key)
            if todo:
                tasks.append((model, todo))

        def execute(task):
            model, todo = task
            lab = self.available.get()
            try:
                key = digest([self.fingerprint, asdict(model), todo]) + '.data.json'
                old = self.resume / 'checkpoints' / key if self.resume else None
                if old and old.exists():
                    data = read(old)
                    if set(data['rows']) != set(todo) or digest(data['rows']) != data['sha256']:
                        raise ValueError('Corrupt replay checkpoint')
                    rows = data['rows']
                    reused = len(rows) * len(lab.seeds)
                else:
                    rows = lab.run(model, todo)
                    reused = 0
                save(self.lab.output / 'checkpoints' / key, {'rows': rows, 'sha256': digest(rows)})
                return model, rows, reused
            finally:
                self.available.put(lab)

        with ThreadPoolExecutor(max_workers=len(self.labs)) as pool:
            for model, rows, reused in pool.map(execute, tasks):
                self.reused += reused
                for cid, row in rows.items():
                    self.cache[indices[model, cid]] = row
        return {model: {cid: self.cache[indices[model, cid]] for cid in cases} for model in models}


class Joint:
    def __init__(self, lab, train, args):
        self.lab, self.train, self.args = lab, train, args
        self.batch = Batch(lab, args.jobs, args.resume_from)
        self.initial = Variant()
        self.rows, self.replies, self.rounds = {}, [], []
        self.edits = options(set.union(*map(roster, train.values())), set.union(*map(owners, train.values())))
        self.formula_errors = check(train, self.edits, lab.output)
        self.baseline = self.batch.run([self.initial], train)[self.initial]
        self.rows[self.initial] = self.baseline

    def key(self, m):
        return rank(self.rows[m], m, self.args.objective)

    def test(self, name, models):
        models = list(dict.fromkeys(models))
        new = [m for m in models if m not in self.rows]
        self.rows.update(self.batch.run(new, self.train))
        best = min(models, key=self.key)
        self.rounds.append({'stage': name, 'new': len(new), 'best': asdict(best),
                            'scores': summarize(self.rows[best])})
        save(self.lab.output / 'progress.data.json', self.rounds)
        return best

    def run(self):
        local = [e for e in self.edits if not e.shared]
        shared = [e for e in self.edits if e.shared]
        # No early exit after a timing tie or regression.
        for name, timing in [('timing', True), ('mechanics', False)]:
            self.test(name, [self.initial] + [Variant((e,)) for e in local
                                            if (e.gap in ('first_effect', 'attack_phase', 'cast_speed_curve')) == timing])
        # Combine independently promising coordinates, then challenge each in context.
        combined = self.initial
        for model in sorted(self.rows, key=self.key, reverse=True):
            if self.key(model) < self.key(self.initial):
                combined = combined.change(model.edits[0])
        best = self.test('combine', [min(self.rows, key=self.key), combined])
        self.stop = 'round_limit'
        for i in count() if self.args.rounds is None else range(self.args.rounds):
            neighbors = [best.change(e) for e in local]
            neighbors.extend(Variant(tuple(x for x in best.edits if x != e)) for e in best.edits)
            next_best = self.test(f'local_{i}', [best, *neighbors])
            if next_best == best:
                self.stop = 'no_better_single_coordinate'
                break
            best = next_best
        # Compare every shared hypothesis in isolation and on the best local explanation.
        # A score gain is never a champion vote and cannot yield an installable patch.
        self.shared = self.test('shared_probes', [best] + [base.change(e) for base in (self.initial, best)
                                                          for e in shared])
        return best

    def finish(self, chosen, dev):
        finalists = list(dict.fromkeys([self.initial, chosen, self.shared]))
        validation = self.batch.run(finalists, dev)
        before = validation[self.initial]
        save(self.lab.output / 'shared.data.json', {'model': asdict(self.shared),
             'training': comparison(self.baseline, self.rows[self.shared]),
             'validation': comparison(before, validation[self.shared]), 'rows': validation[self.shared],
             'approval': 'diagnostic_only_no_votes'})
        gaps = read(STORE / 'rules/agents/gaps.data.json')
        coverage = Counter(e.gap for e in self.edits)
        if not all(Variant((e,)) in self.rows for e in self.edits):
            raise RuntimeError('Incomplete single-coordinate sweep')
        trials = []
        for edit in self.edits:
            rows = self.rows[Variant((edit,))]
            trials.append({'edit': asdict(edit), 'shared': edit.shared,
                           'changed_endings': [k for k, r in rows.items() if r['endings'] != self.baseline[k]['endings']],
                           'scores': summarize(rows)})
        save(self.lab.output / 'trials.data.json', trials)
        self.details = {'unresolved_formulas': self.formula_errors, 'reused_simulations': self.batch.reused,
                        'local_stop': self.stop,
                        'untested_open_rules': [g['id'] for g in gaps if g['status'] == 'open' and not coverage[g['id']]],
                        'unchanged_ending_trials': sum(not t['changed_endings'] for t in trials),
                        'exhaustive': False, 'single_trials': len(self.edits),
                        'coverage': {g['id']: coverage[g['id']] for g in gaps if g['status'] == 'open'},
                        'fixed_rules': [g['id'] for g in gaps if g['status'] != 'open'],
                        'shared': asdict(self.shared), 'shared_approval': 'diagnostic_only_no_votes',
                        'remaining': [k for k, r in validation[chosen].items() if r['exact_board'] != 1]}
        self.lab.calls.extend(c for other in self.batch.labs[1:] for c in other.calls)
        return before, validation[chosen]
