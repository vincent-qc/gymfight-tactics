"""A small, auditable grammar of movement hypotheses. Never evaluate agent code."""
from dataclasses import asdict, dataclass, replace


CHASE = {
    'constant': '{delay}',
    'attack_period': '({delay} / self.attack_speed(u))',
    'range': '({delay} * u.stat("range") / 4)',
}
ORDER = {
    'shuffle': '',
    'short_first': 'u.stat("range")',
    'fast_first': '-self.attack_speed(u)',
}
# Engineering search bounds, not measured client timings.
BOUNDS = {'delay': (0., .50, .15), 'step': (.15, .35, .05)}


@dataclass(frozen=True)
class Model:
    chase: str = 'constant'
    order: str = 'shuffle'
    delay: float = .25
    step: float = .25

    def __post_init__(self):
        if self.chase not in CHASE or self.order not in ORDER:
            raise ValueError('Unknown movement hypothesis')
        for name, (lo, hi, _) in BOUNDS.items():
            x = getattr(self, name)
            if type(x) not in (float, int) or not lo <= x <= hi:
                raise ValueError(f'{name} must be in [{lo}, {hi}]')

    def structure(self):
        return self.chase, self.order

    def neighbors(self, iteration):
        for name, (lo, hi, width) in BOUNDS.items():
            for sign in (-1, 1):
                x = round(getattr(self, name) + sign * width / 2**iteration, 6)
                if lo <= x <= hi:
                    yield replace(self, **{name: x})

    def render(self, source):
        """Compile only known fragments. Fail closed on drift, including for baseline."""
        gate = 'if self.t<=.25 and u.stat("range")>1:continue'
        step = 'u.next_action=self.t+.25/(overtime.state(self.t)'
        order = 'self.rng.shuffle(order)'
        for anchor in (gate, step, order):
            if source.count(anchor) != 1:
                raise ValueError(f'Recheck model templates against engine: {anchor}')
        if self.chase != 'constant' or self.delay != .25:
            source = source.replace(gate, gate.replace('.25', CHASE[self.chase].format(delay=self.delay)))
        if self.step != .25:
            source = source.replace(step, step.replace('.25', str(self.step)))
        if self.order != 'shuffle':
            # Stable sort preserves the shuffled tie order and consumes no extra RNG.
            source = source.replace(order, order + '\n        order.sort(key=lambda u: ' + ORDER[self.order] + ')')
        return source


def children(parent, position_first):
    axes = [('chase', CHASE), ('order', ORDER)]
    for axis, options in axes if position_first else reversed(axes):
        for key in options:
            if key != getattr(parent, axis):
                yield replace(parent, **{axis: key})


def prompt(history, parents, limit):
    return {
        'task': 'Propose shared movement rules explaining early errors and historical counterexamples. '
                'Return JSON {"proposals":[{"model":{...},"reason":"..."}],'
                '"input_tokens":0,"output_tokens":0}. Use only the listed choices, no code. '
                'Each proposal is independently calibrated and replayed. Omit unknown token counts.',
        'limit': limit, 'chase': CHASE, 'order': ORDER, 'bounds_min_max_step': BOUNDS,
        'parents': [asdict(p) for p in parents], 'training_history': history,
    }
