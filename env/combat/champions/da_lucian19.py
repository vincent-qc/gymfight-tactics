"""Lucian: editable initial combat hypothesis, not client-certified."""
from env.combat.behavior import cast_plan, attack_plan, distance
CHAMPION_ID = 'DA_Lucian19'
PLAN = {'cast': [{'kind': 'physical',
           'values': [98.0, 147.0, 223.0],
           'targets': 'target',
           'radius': 1,
           'hits': 2,
           'scaling': 'ad_ratio',
           'enabled': True}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.93,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'mana_lock_seconds': 0.93,
 'source_cast_seconds': 0.93,
 'source_lock_seconds': 0.93,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'ADDamage': [90, 90, 135, 205, 205], 'APDamage': [8, 8, 12, 18, 18]}

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    attack_plan(sim, u, target, PLAN)

def on_cast(sim, u, target):
    from env.combat.engine import neighbors
    occupied={v.pos for v in sim.units if v.alive}
    options=[p for p in neighbors(u.pos) if p not in occupied and distance(p,target.pos)<=u.stat('range')]
    if options:
        previous=u.pos;u.pos=min(options,key=lambda p:(distance(p,target.pos),p));sim.emit('move',u,position=list(u.pos),previous=list(previous),label='lucian_dash')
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
