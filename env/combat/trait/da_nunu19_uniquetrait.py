"""Disco heals the team every second. Nunu's fifth cast grants Disco Fever."""
from env.combat.trait.helpers import get, recur, register
TRAIT_ID = 'DA_Nunu19_UniqueTrait'


def apply(sim, u, member, v, counts):
    register(u, TRAIT_ID, member, v)
    period = v['PercentHealthTickRate']
    def pulse():
        sim.heal(u, u.stat('max_hp') * v['PercentHealthPerSecond'] * period, u)
    recur(sim, u, TRAIT_ID, period, pulse)


def on_cast(sim, u):
    state = get(u, TRAIT_ID)
    if not state.get('member'):
        return
    v = state['variables']
    if u.casts < v['CastRequirement']:
        return
    for ally in sim.living(u.team):
        other = get(ally, TRAIT_ID)
        if other and not other.get('fever'):
            other['fever'] = True
            sim.buff(ally, 'as', ally.base_as * v['PercentAttackSpeed'])
