"""One Monster Band grants immunity and shifts combat stats on the first cast."""
from env.combat.trait.helpers import get, register

TRAIT_ID = 'DA_BaronNashor19_UniqueTrait'


def apply(sim, u, member, v, counts):
    register(u, TRAIT_ID, member, v)
    if member:
        sim.cc(u, 'immune', sim.max_time)


def _scale(unit, factor):
    factors = unit.traits_state.setdefault('stat_factors', {})
    for key in ('ad', 'ap', 'as', 'crit'):
        factors[key] = factors.get(key, 1.) * factor


def on_cast(sim, u):
    state = get(u, TRAIT_ID)
    if not state.get('member') or u.casts != 1 or state.get('triggered'):
        return
    state['triggered'] = True
    fraction = .30 if u.star == 3 else state['variables']['UniqueTrait_StatSteal']
    # Assume one gain for Baron regardless of how many opponents are in play.
    _scale(u, 1 + fraction)
    for enemy in sim.enemies(u):
        _scale(enemy, 1 - fraction)
