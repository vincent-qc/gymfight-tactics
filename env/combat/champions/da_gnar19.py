"""Gnar: editable initial combat hypothesis, not client-certified."""
from env.combat.behavior import cast_plan, attack_plan, distance
CHAMPION_ID = 'DA_Gnar19'
PLAN = {'cast': [],
 'passive': {'every': 3,
             'kind': 'physical',
             'values': [120, 180, 270],
             'scaling': 'ad_ratio',
             'enabled': True},
 'passive_only': True,
 'cast_seconds': 0,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'basic_attack_replacement_every': 3,
 'mana_lock_seconds': 0,
 'source_cast_seconds': 0,
 'source_lock_seconds': 0,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'ADDamage': [120, 120, 180, 270, 270]}

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    attack_plan(sim, u, target, PLAN)
    # Pinned AttackSpeedCalc1: 9% attack speed, scaled by current AP.
    if u.attacks%3==0:sim.buff(u,'as',u.base_as*.09*u.stat('ap')/100)

def on_cast(sim, u, target):
    cast_plan(sim, u, target, PLAN)

def on_tick(sim, u, dt):
    second = int(sim.t)
    if u.champion_state.get('last_second', -1) == second:
        return
    u.champion_state['last_second'] = second

def modify_incoming_damage(sim, u, amount):
    return amount

def on_death(sim, u):
    return False

def on_kill(sim, u, target):
    pass


BASE_STATS_OVERRIDES = {}

def _packet(sim, u, target, index, multiplier=1):
    from env.combat.behavior import value
    op = PLAN['cast'][index]
    n = value(u, op) * multiplier
    if op['kind'] == 'heal': return sim.heal(target, n, u)
    if op['kind'] == 'shield': return sim.shield(target, n, op.get('duration', 4))
    return sim.damage(u, target, n, op['kind'])

def _upgraded(u):
    return bool(u.champion_state.get('heartsteel_upgraded', False))

def _active(sim, u, trait):
    return trait in getattr(sim, 'active_traits', [{}, {}])[u.team]
