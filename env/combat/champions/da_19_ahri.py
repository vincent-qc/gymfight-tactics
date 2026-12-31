"""Ahri: editable initial combat hypothesis, not client-certified."""
from env.combat.behavior import cast_plan, attack_plan, distance
CHAMPION_ID = 'DA_19_Ahri'
PLAN = {'cast': [{'kind': 'magic',
           'values': [27.0, 40.0, 400.0],
           'targets': 'target',
           'radius': 1,
           'hits': 6,
           'scaling': 'ap',
           'enabled': True},
          {'kind': 'magic',
           'values': [235.0, 350.0, 2000.0],
           'targets': 'area',
           'radius': 2,
           'hits': 1,
           'scaling': 'ap',
           'origin': 'legacy_range_based',
           'enabled': True}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.944,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'effect_seconds': 0.516,
 'mana_lock_seconds': 0.944,
 'source_cast_seconds': 0.944,
 'source_lock_seconds': 0.944,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {}
PLAN['cast'][0]['hits_counter'] = 'foxfires'
PLAN['cast'][0]['hits_default'] = 6
FOX_FIRES_PER_CAST = (2, 2, 4)
MAX_FOX_FIRES = 14

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    attack_plan(sim, u, target, PLAN)

def on_cast(sim, u, target):
    n=u.champion_state.get('foxfires', PLAN['cast'][0]['hits_default'])
    if u.champion_state.get('flow',False):
        _packet(sim,u,target,1)
        others=[v for v in sim.enemies(u) if distance(v.pos,target.pos)<=PLAN['cast'][1]['radius']]
        for v in others:_packet(sim,u,v,0,n/max(1,len(others)))
    else:
        for _ in range(n):_packet(sim,u,target,0)
    u.champion_state['foxfires']=min(MAX_FOX_FIRES, n + FOX_FIRES_PER_CAST[u.star - 1])
    if u.champion_state['foxfires']>=MAX_FOX_FIRES:u.champion_state['flow']=True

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
