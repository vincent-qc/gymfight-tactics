"""Ezreal: editable initial combat hypothesis, not client-certified."""
from env.combat.behavior import cast_plan, attack_plan, distance
CHAMPION_ID = 'DA_Ezreal19'
PLAN = {'cast': [{'kind': 'physical',
           'values': [230.0, 345.0, 530.0],
           'targets': 'target',
           'radius': 1,
           'hits': 1,
           'scaling': 'ad_ratio',
           'enabled': True},
          {'kind': 'physical',
           'values': [75.9, 113.85, 174.9],
           'targets': 'area',
           'radius': 1,
           'hits': 1,
           'scaling': 'ad_ratio',
           'origin': 'legacy_range_based',
           'enabled': True,
           'terms': [{'values': [33.0, 230.0, 345.0], 'scaling': 'flat'}],
           'source_calculation': 'Secondary Damage'}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.666,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'mana_lock_seconds': 0.666,
 'source_cast_seconds': 0.666,
 'source_lock_seconds': 0.666,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'ADDamage': [200, 200, 300, 460, 460], 'APDamage': [30, 30, 45, 70, 70]}

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    attack_plan(sim, u, target, PLAN)

def on_cast(sim, u, target):
    mult=1.25 if _upgraded(u) else 1
    _packet(sim,u,target,0,mult)
    radius=2 if _upgraded(u) and u.casts%3==0 else 1
    for v in sim.enemies(u):
        if v is not target and distance(v.pos,target.pos)<=radius:_packet(sim,u,v,1,mult)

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
