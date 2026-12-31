"""Jax: editable initial combat hypothesis, not client-certified."""
from env.combat.patch19_2 import apply_spell
from env.combat.behavior import cast_plan, attack_plan, distance
CHAMPION_ID = 'DA_Jax19'
PLAN = {'cast': [{'kind': 'magic',
           'values': [200.0, 300.0, 480.0],
           'targets': 'target',
           'radius': 2,
           'hits': 1,
           'scaling': 'ap',
           'enabled': True},
          {'kind': 'magic',
           'values': [50.0, 75.0, 115.0],
           'targets': 'nearest',
           'radius': 1,
           'hits': 1,
           'scaling': 'ap',
           'enabled': True,
           'count': 2,
           'condition': {'trait': 'DA_EDM19'}}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.576,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'effect_seconds': 0.42,
 'mana_lock_seconds': 0.576,
 'source_cast_seconds': 0.576,
 'source_lock_seconds': 0.576,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'APDamage': [200, 200, 300, 480, 480], 'EDMAPDamage': [50, 50, 75, 115, 115]}
apply_spell(CHAMPION_ID, SOURCE_VARIABLES, PLAN)

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    attack_plan(sim, u, target, PLAN)

def on_cast(sim, u, target):
    lost=_packet(sim,u,target,0)
    sim.heal(u,lost*.2,u)
    sim.buff(u,'as',u.base_as*.15)
    if _active(sim,u,'DA_EDM19') or u.champion_state.get('edm_upgraded',False):
        for v in sim.nearest(u)[:2]:_packet(sim,u,v,1)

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
