"""Candidate search, calibration, and training-only agent feedback."""
from collections import Counter
from dataclasses import asdict, replace
from statistics import mean
import json
import random
import subprocess

from training.repair.local import Effect, bounds, climb
from training.repair.models import Model, children, prompt
from training.repair.scores import disagreement, summarize
from training.runner import save


def select(lab, pool, budget, active, seed):
    ids = sorted(pool)
    random.Random(seed).shuffle(ids)
    ranking = {}
    if active and budget < len(ids):
        committee = [Model(), Model(chase='range', delay=.40), Model(order='short_first')]
        forecasts = [lab.run(m, pool, opening=True) for m in committee]
        ranking = {k: disagreement([p[k] for p in forecasts]) for k in ids}
        ids.sort(key=ranking.get, reverse=True)
    return {k: pool[k] for k in ids[:budget]}, ranking


def paired(before, after):
    return {cid: {field: after[cid][field] - base[field] for field in ('loss', 'distribution', 'mismatches', 'exact_board', 'exact_survivors', 'ending')
                  if base.get(field) is not None and after[cid].get(field) is not None}
            for cid, base in before.items()}


def context(model, rows, base):
    errors = Counter()
    examples = []
    for cid, row in rows.items():
        first = [e for e in row['first_mismatch'] if e]
        errors.update(e['field'] for e in first)
        if first:
            examples.append({'id': cid, **min(first, key=lambda e: e['t'])})
    changes = paired(base, rows)
    ordered = sorted(changes, key=lambda cid: changes[cid]['loss'])
    return {'model': asdict(model), 'scores': summarize(rows), 'first_error_counts': dict(errors),
            'examples': sorted(examples, key=lambda e: e['t'])[:4],
            'contrasts': {cid: changes[cid] for cid in ordered[:2] + ordered[-2:]}}


def ask(agent, request, output, iteration):
    """Trusted local adapter only. Responses are data, never shell or Python code."""
    save(output / f'prompt-{iteration}.data.json', request)
    if not agent:
        return [], None
    reply = subprocess.run([str(agent.resolve())], input=json.dumps(request), text=True,
                           capture_output=True, timeout=600, check=True)
    data = json.loads(reply.stdout)
    proposals = data['proposals']
    if not isinstance(proposals, list) or not 0 < len(proposals) <= request['limit']:
        raise ValueError('Invalid number of agent proposals')
    for key in ('input_tokens', 'output_tokens'):
        if key in data and (not isinstance(data[key], int) or isinstance(data[key], bool) or data[key] < 0):
            raise ValueError('Invalid token count')
    models = []
    for p in proposals:
        if not isinstance(p.get('reason'), str) or not p['reason'].strip():
            raise ValueError('Every agent proposal needs a reason')
        models.append(Model(**p['model']))
    save(output / f'reply-{iteration}.data.json', data)
    return models, data


class Search:
    def __init__(self, lab, train, args, prior=()):
        self.lab, self.train, self.args = lab, train, args
        self.rows, self.history, self.replies = {}, [], []
        self.initial = Effect(args.champion, bounds(args.champion)[1]) if args.method == 'local' else Model()
        self.baseline = self.evaluate(self.initial)
        self.prior = prior

    def evaluate(self, model):
        if model not in self.rows:
            self.rows[model] = self.lab.run(model, self.train)
        return self.rows[model]

    def objective(self, model):
        values = [r[self.args.objective] for r in self.evaluate(model).values()]
        if None in values:
            raise ValueError('Ending optimization requires known terminal survival for all starting actors')
        return mean(values)

    def calibrate(self, model):
        # Paired pattern search. Halve the grid spacing after each full poll.
        for iteration in range(self.args.polls):
            model = min([model, *model.neighbors(iteration)], key=self.objective)
        return model

    def run(self):
        args = self.args
        if args.method == 'local':
            return climb(args.champion, args.polls, self.objective)
        if args.method == 'frozen':
            return Model()
        if args.method == 'numerical':
            return self.calibrate(Model())
        def structure_only(m):
            return replace(m, delay=Model().delay, step=Model().step) if args.method == 'structural' else m

        parents = list(dict.fromkeys([Model(), *map(structure_only, self.prior)]))
        for m in parents:
            self.evaluate(m)
        visited = set()
        best = {}
        for iteration in range(args.rounds):
            feedback = [context(m, self.rows[m], self.baseline) for m in parents]
            # Include rejected structures in the next critique as counterexamples.
            feedback.extend(context(m, self.rows[m], self.baseline) for m in best.values() if m not in parents)
            self.history.append(feedback)
            request = prompt(self.history, parents, args.width)
            proposals, reply = ask(args.agent, request, self.lab.output, iteration)
            if reply:
                self.replies.append(reply)
            else:
                for parent, info in zip(parents, feedback):
                    counts = info['first_error_counts']
                    proposals.extend(children(parent, counts.get('position', 0) >= max(counts.values(), default=0)))
            # Breadth first within each round. Keep distinct structures in the beam.
            if iteration == 0:
                proposals = parents + proposals
            fresh = []
            for m in proposals:
                m = structure_only(m)
                key = m if reply else m.structure()
                if key not in visited:
                    visited.add(key)
                    fresh.append(m)
                    if len(fresh) == args.width + (len(parents) if iteration == 0 else 0):
                        break
            if not fresh:
                break
            candidates = parents + [m if args.method == 'structural' else self.calibrate(m) for m in fresh]
            best = {}
            for m in sorted(candidates, key=self.objective):
                best.setdefault(m.structure(), m)
            parents = list(best.values())[:args.beam]
            save(self.lab.output / f'round-{iteration}.data.json',
                 [context(m, self.rows[m], self.baseline) for m in best.values()])
        return parents[0]
