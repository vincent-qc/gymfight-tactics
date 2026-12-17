"""Janna: editable initial combat hypothesis, not client-certified."""
from env.combat.behavior import cast_plan, attack_plan, distance
CHAMPION_ID = 'DA_Janna19'
PLAN = {'cast': [{'kind': 'magic',
           'values': [155.0, 250.0, 9999.0],
           'targets': 'nearest',
           'radius': 1,
           'hits': 1,
           'count': 3,
           'scaling': 'ap',
           'enabled': True},
          {'kind': 'magic',
           'values': [1950.0, 3000.0, 9000.0],
           'targets': 'nearest',
           'radius': 1,
           'hits': 1,
           'count': 3,
           'scaling': 'ap',
           'enabled': True}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1.502,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'effect_seconds': 0.337,
 'mana_lock_seconds': 1.502,
 'source_cast_seconds': 1.502,
 'source_lock_seconds': 1.502,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'NumCastsForStorm': [4, 4, 4, 1, 1],
 'MissileDamageAP': [155, 155, 250, 9999, 9999],
 'StormDamageAP': [1950, 1950, 3000, 9000, 9000]}

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    attack_plan(sim, u, target, PLAN)

def on_cast(sim, u, target):
    for v in sim.nearest(u)[:3]:_packet(sim,u,v,0)
    if u.casts>=SOURCE_VARIABLES['NumCastsForStorm'][u.star] and not u.champion_state.get('heavens_gale'):
        u.champion_state['heavens_gale']=True
        for tick in range(1,46):
            def gale():
                if u.alive:
                    for v in sim.enemies(u):_packet(sim,u,v,1,1/45)
            sim.later(tick,gale)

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
