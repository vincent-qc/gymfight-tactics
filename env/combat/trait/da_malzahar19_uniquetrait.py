"""Composer: documented trait rules; unresolved parts are in audit.data.json."""
from env.combat.trait.helpers import register, traits

TRAIT_ID = 'DA_Malzahar19_UniqueTrait'


def apply(sim, u, member, v, counts):
    register(u, TRAIT_ID, member, v)
    team = sim.living(u.team)
    if u is not team[0]:
        return
    values = [ally.initial_state['ensemble_members'] for ally in team
              if TRAIT_ID in traits(ally) and 'ensemble_members' in ally.initial_state]
    if any(type(n) is not int or not 0 <= n <= 5 or n != values[0] for n in values):
        raise ValueError('Composer requires a shared ensemble_members count from 0 to 5')
    if values and values[0]:
        bonus = 100 * v['UniqueTrait_APPerInstrument'] * values[0]
        for ally in team:
            multiplier = 1 + v['UniqueTrait_MalzaharBonusAPPercent'] if TRAIT_ID in traits(ally) else 1
            sim.buff(ally, 'ap', bonus * multiplier)
