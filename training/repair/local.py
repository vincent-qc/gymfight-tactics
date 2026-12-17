"""Single-champion first-effect calibration with the domain randomization bounds."""
import ast
from collections import Counter
from dataclasses import dataclass
from importlib import import_module

from env.combat.timing import PROFILES


def bounds(cid):
    profile = PROFILES[cid]
    plan = import_module('env.combat.champions.' + profile['module']).PLAN
    if (profile['cast'].get('hitSeconds') is not None or 'effect_seconds' in profile['plan_locks']
            or plan.get('passive_only')):
        return None
    base = plan.get('effect_seconds', plan['cast_seconds'])
    width = max(.05, .2 * base)
    return max(0., base - width), base, base + width


def focus(train, champion):
    counts = Counter(cid for case in train.values()
                     for cid in {u['champion'] for board in case['boards'] for u in board})
    if champion is None:
        champion = next((cid for cid in sorted(counts, key=lambda k: (-counts[k], k))
                         if bounds(cid) is not None), None)
    if champion not in counts or bounds(champion) is None:
        raise ValueError('Need a training champion with an unpinned, active first-effect delay')
    return champion


@dataclass(frozen=True)
class Effect:
    champion: str
    effect_seconds: float

    def render(self, source):
        limits = bounds(self.champion)
        if not limits or not limits[0] <= self.effect_seconds <= limits[2]:
            raise ValueError('Protected or out-of-range first-effect delay')
        assignments = {n.targets[0].id: n.value for n in ast.parse(source).body
                       if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)}
        plan = assignments['PLAN']
        if ast.literal_eval(assignments['CHAMPION_ID']) != self.champion or not isinstance(plan, ast.Dict):
            raise ValueError('Wrong champion or nonliteral plan')
        if self.effect_seconds == limits[1]:
            return source
        # AST offsets count UTF-8 bytes. Keep every other literal and comment intact.
        lines = source.encode().splitlines(keepends=True)
        for key, value in zip(plan.keys, plan.values):
            if ast.literal_eval(key) == 'effect_seconds':
                i = value.lineno - 1
                lines[i] = lines[i][:value.col_offset] + str(self.effect_seconds).encode() + lines[i][value.end_col_offset:]
                break
        else:
            i = plan.lineno - 1
            start = plan.col_offset + 1
            lines[i] = lines[i][:start] + f"'effect_seconds': {self.effect_seconds}, ".encode() + lines[i][start:]
        return b''.join(lines).decode()


def climb(champion, polls, objective):
    lo, base, hi = bounds(champion)
    best = Effect(champion, base)
    for i in range(polls):
        delta = (hi - base) / 2**(i + 1)
        choices = [best]
        for step in (-2, -1, 1, 2):
            value = min(hi, max(lo, round(best.effect_seconds + delta * step, 7)))
            choices.append(Effect(champion, value))
        best = min(choices, key=objective)
    return best
