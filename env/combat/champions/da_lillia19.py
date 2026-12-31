"""Lillia: editable initial combat hypothesis, not client-certified."""
from env.combat.patch19_2 import apply_spell
from env.combat.behavior import cast_plan, attack_plan, distance
CHAMPION_ID = 'DA_Lillia19'
PLAN = {'cast': [{'kind': 'heal',
           'values': [305.0, 375.0, 575.0],
           'targets': 'self',
           'duration': 4,
           'scaling': 'ap',
           'enabled': True},
          {'kind': 'magic',
           'values': [120.0, 180.0, 270.0],
           'targets': 'target',
           'radius': 1,
           'hits': 1,
           'scaling': 'ap',
           'enabled': True}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1.364,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'effect_seconds': 0.789,
 'mana_lock_seconds': 1.364,
 'source_cast_seconds': 1.364,
 'source_lock_seconds': 1.364,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'HealAmount': [305, 305, 375, 575, 575], 'Damage': [120, 120, 180, 270, 270]}
apply_spell(CHAMPION_ID, SOURCE_VARIABLES, PLAN)

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    attack_plan(sim, u, target, PLAN)

def on_cast(sim, u, target):
    _packet(sim,u,u,0)
    for v in sim.enemies(u):
        if distance(v.pos,target.pos)<=1:_packet(sim,u,v,1);sim.cc(v,'weaken_amp',5)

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
