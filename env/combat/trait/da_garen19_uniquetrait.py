"""Synthwave: one lifeline shield from this combat's received healing and shields."""
from env.combat.trait.helpers import get, register
TRAIT_ID = 'DA_Garen19_UniqueTrait'


def apply(sim, u, member, v, counts):
    register(u, TRAIT_ID, member, v)


def on_damaged(sim, u, source, amount):
    state = get(u, TRAIT_ID)
    if not state.get('member') or state.get('triggered'):
        return
    hp, max_hp = sim.hit_health(u)
    if not 0 < hp / max_hp <= state['variables']['UniqueTrait_HealthThreshold']:
        return
    state['triggered'] = True
    variables = state['variables']
    received = u.kernel_state.get('healing_received', 0) + u.kernel_state.get('shielding_received', 0)
    sim.shield(u, received * variables['UniqueTrait_PercentHealShieldRepeat'], variables['UniqueTrait_ShieldDuration'])


on_deferred_damage = on_damaged
