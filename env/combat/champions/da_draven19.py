"""Draven: editable initial combat hypothesis, not client-certified."""
from env.combat.behavior import cast_plan, attack_plan, distance
CHAMPION_ID = 'DA_Draven19'
PLAN = {'cast': [{'kind': 'physical',
           'values': [155.0, 235.0, 370.0],
           'targets': 'target',
           'radius': 1,
           'hits': 1,
           'scaling': 'ad_ratio',
           'enabled': True},
          {'kind': 'physical',
           'values': [140.0, 215.0, 335.0],
           'targets': 'area',
           'radius': 1,
           'hits': 1,
           'scaling': 'ad_ratio',
           'terms': [{'values': [125, 190, 300], 'scaling': 'ad_ratio'},
                     {'values': [15, 25, 35], 'scaling': 'ap'}],
           'origin': 'legacy_range_based',
           'enabled': True}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1.655,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'mana_lock_seconds': 1.655,
 'source_cast_seconds': 1.655,
 'source_lock_seconds': 1.655,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'BladeDamage': [155, 155, 235, 370, 370],
 'BladeRiftPerSecondAD': [125, 125, 190, 300, 300],
 'BladeRiftPerSecondAP': [15, 15, 25, 35, 35]}

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    attack_plan(sim, u, target, PLAN)

def on_cast(sim, u, target):
    _packet(sim,u,target,0)
    center=target.pos
    for tick in (1,2,3):
        def vortex(center=center):
            if not u.alive:return
            victims=[v for v in sim.enemies(u) if distance(v.pos,center)<=1]
            for v in victims:_packet(sim,u,v,1,1/max(1,len(victims)))
        sim.later(tick,vortex)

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
