"""Camille: editable initial combat hypothesis, not client-certified."""
from env.combat.behavior import cast_plan, attack_plan, distance
CHAMPION_ID = 'DA_Camille19'
PLAN = {'cast': [{'kind': 'physical',
           'values': [240.0, 360.0, 585.0],
           'targets': 'area',
           'radius': 1,
           'hits': 1,
           'scaling': 'ad_ratio',
           'origin': 'legacy_range_based',
           'enabled': True}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.895,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'effect_seconds': 0.525,
 'mana_lock_seconds': 0.895,
 'source_cast_seconds': 0.895,
 'source_lock_seconds': 0.895,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'PassiveDamage': [90, 90, 135, 210, 210],
 'ADDamage': [180, 180, 270, 450, 450],
 'APDamage': [60, 60, 90, 135, 135]}

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    attack_plan(sim, u, target, PLAN)

def on_cast(sim, u, target):
    cast_plan(sim,u,target,PLAN)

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
    victims=sim.nearest(u)
    if victims:sim.damage(u,victims[0],[90,135,210][u.star-1]*u.stat('ad')/max(1,u.base_ad),'physical',label='passive')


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
