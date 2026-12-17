"""Run paired experiments in a disposable copy. Cache only within one search."""
from dataclasses import asdict
from difflib import unified_diff
from pathlib import Path
import shutil
import sys

from env.lib.process import execute
from env.lib.version import model_manifest
from training.collect import combat_augments
from training.constraints import validate_policy
from training.runner import ROOT, STORE, digest, freeze, read, save


def inputs(case, opening):
    if opening:
        # Blind acquisition can use starting boards and configuration only.
        config = {k: v for k, v in case.get('config', {}).items() if k in ('stage', 'traits', 'dt')}
        return {'boards': case['boards'], 'config': config, 'combat_tags': combat_augments(case)}
    return dict(case, combat_tags=combat_augments(case))


class Lab:
    def __init__(self, work, output, seeds, champion=None):
        self.work, self.output, self.seeds = work, output, seeds
        self.cache, self.calls = {}, []
        self.base = STORE / 'baseline/env'
        if model_manifest({}, self.base) != read(self.base.parent / 'manifest.data.json'):
            raise ValueError('Frozen source baseline changed')
        self.manifest = freeze(ROOT, work)
        shutil.copytree(Path(__file__).parent, work / 'training/repair', ignore=shutil.ignore_patterns('__pycache__'))
        self.target = work / 'env/combat/engine.py'
        if champion:
            from env.combat.timing import PROFILES
            self.target = self.target.parent / 'champions' / (PROFILES[champion]['module'] + '.py')
        self.source = self.target.read_text()
        self.originals = {}
        self.modified = set()

    def original(self, name):
        if name not in self.originals:
            self.originals[name] = (self.work / 'env/combat' / name).read_text()
        return self.originals[name]

    def files(self, model):
        if hasattr(model, 'render_files'):
            return model.render_files(self.original)
        name = self.target.relative_to(self.work / 'env/combat').as_posix()
        self.original(name)
        return {name: model.render(self.source)}

    def install(self, model):
        files = self.files(model)
        for name in self.modified | files.keys():
            (self.work / 'env/combat' / name).write_text(files.get(name, self.original(name)))
        self.modified = set(files)
        return {name: digest(code) for name, code in files.items()}

    def patch(self, model):
        return ''.join(line for name, code in sorted(self.files(model).items())
                       for line in unified_diff(self.original(name).splitlines(True), code.splitlines(True),
                                                'a/env/combat/' + name, 'b/env/combat/' + name))

    def run(self, model, cases, opening=False):
        key = model, opening
        records = self.cache.setdefault(key, {})
        todo = {k: inputs(c, opening) for k, c in cases.items() if k not in records}
        if todo:
            hashes = self.install(model)
            errors = validate_policy(self.base, self.work / 'env')
            if errors:
                raise ValueError(f'Fixed facts changed: {errors}')
            request = self.work / 'request.data.json'
            result = self.work / 'result.data.json'
            save(request, {'cases': todo, 'seeds': self.seeds, 'opening': opening})
            status = execute([sys.executable, '-I', '-B', str(self.work / 'training/repair/worker.py'),
                              str(request), str(result)], self.work, self.output / 'worker.log',
                             timeout=max(60, len(todo) * len(self.seeds) * 10), memory_mb=800)
            if not status['ok']:
                raise RuntimeError(f'Worker failed: {status}')
            records.update(read(result))
            self.calls.append({'model': asdict(model), 'opening': opening, 'ids': list(todo),
                               'simulations': len(todo) * len(self.seeds), 'seconds': status['seconds'],
                               'files': hashes, 'seeds': self.seeds})
            save(self.output / 'calls.data.json', self.calls)
        return {cid: records[cid] for cid in cases}
