"""Run in a fresh interpreter with only the frozen experiment on the import path."""
import sys
from pathlib import Path

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from env.combat.engine import Combat
from training.runner import read, save
from training.repair.scores import score


class SparseCombat(Combat):
    """Keep both neighbor ticks for alignment, plus the initial and true final states."""
    def __init__(self, *args, times, **kwargs):
        self.observation_times = times
        super().__init__(*args, **kwargs)

    def capture(self):
        if (self.t == 0 or self.t >= self.max_time or not self.living(0) or not self.living(1)
                or any(abs(round(self.t, 5) - t) <= self.dt + 1e-8 for t in self.observation_times)):
            super().capture()


def evaluate(request):
    results = {}
    for cid, case in request['cases'].items():
        config = case.get('config', {})
        if request['opening']:
            # No reference labels, future item changes, or terminal time in this request.
            config = dict(config, max_time=2.)
        times = [frame['t'] for frame in case.get('snapshots', [])]

        def simulations():
            for seed in request['seeds']:
                yield SparseCombat(case['boards'], **config, seed=seed, times=times,
                                   snapshot_interval=config.get('dt', .05), augments=case['combat_tags']).run()

        if request['opening']:
            positions = {}
            for replay in simulations():
                units = {u['id']: u for u in replay['snapshots'][-1]['units']}
                for side, board in enumerate(case['boards']):
                    for i in range(len(board)):
                        uid = f'{side}:{i}'
                        unit = units[uid]
                        positions.setdefault(uid, []).append([*unit['position'], unit['alive']])
            results[cid] = positions
        else:
            results[cid] = score(case, simulations())
    return results


if __name__ == '__main__':
    from training.repair.frozen import frozen_manifests
    with frozen_manifests():
        save(sys.argv[2], evaluate(read(sys.argv[1])))
