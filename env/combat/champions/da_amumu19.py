"""Amumu: editable initial combat hypothesis, not client-certified."""
from env.combat.behavior import cast_plan, attack_plan, distance
CHAMPION_ID = 'DA_Amumu19'
PLAN = {'cast': [{'kind': 'heal',
           'values': [450.0, 575.0, 725.0],
           'targets': 'self',
           'duration': 4,
           'scaling': 'ap',
           'enabled': True},
          {'kind': 'magic',
           'values': [100.0, 150.0, 240.0],
           'targets': 'nearest',
           'radius': 2,
           'hits': 1,
           'count': 4,
           'scaling': 'ap',
           'enabled': True},
          {'kind': 'stun',
           'values': [1.25, 1.5, 1.75],
           'targets': 'nearest',
           'radius': 1,
           'scaling': 'flat',
           'origin': 'legacy_range_based',
           'enabled': True,
           'count': 4}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.005,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'mana_lock_seconds': 0.005,
 'source_cast_seconds': 0.005,
 'source_lock_seconds': 0.005,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'StunDuration': [1.25, 1.25, 1.5, 1.75, 1.75],
 'HealAP': [450, 450, 575, 725, 725],
 'SpellDamageAP': [100, 100, 150, 240, 240]}

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    attack_plan(sim, u, target, PLAN)

def on_cast(sim, u, target):
    _packet(sim,u,u,0)
    for v in sim.nearest(u)[:4]:
        _packet(sim,u,v,1);sim.cc(v,'stun',SOURCE_VARIABLES['StunDuration'][u.star])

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
