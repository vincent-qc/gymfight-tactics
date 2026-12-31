"""Leona: editable initial combat hypothesis, not client-certified."""
from env.combat.patch19_2 import apply_spell
from env.combat.behavior import cast_plan, attack_plan, distance
CHAMPION_ID = 'DA_Leona19'
PLAN = {'cast': [{'kind': 'shield',
           'values': [625.0, 775.0, 2000.0],
           'targets': 'self',
           'duration': 4,
           'scaling': 'ap',
           'enabled': True},
          {'kind': 'magic',
           'values': [50.0, 75.0, 1500.0],
           'targets': 'target',
           'radius': 1,
           'hits': 1,
           'scaling': 'ap',
           'enabled': True}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1.622,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'effect_seconds': 0.663,
 'mana_lock_seconds': 4,
 'source_cast_seconds': 1.622,
 'source_lock_seconds': 4,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'NumLasers': [7, 7, 7, 25, 25],
 'ShieldAP': [625, 625, 775, 2000, 2000],
 'LaserDamageAP': [50, 50, 75, 1500, 1500]}
apply_spell(CHAMPION_ID, SOURCE_VARIABLES, PLAN)

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    attack_plan(sim, u, target, PLAN)

def on_cast(sim, u, target):
    _packet(sim,u,u,0)
    for beam in range(SOURCE_VARIABLES['NumLasers'][u.star]):
        victims=sim.nearest(u)
        if not victims:break
        v=victims[beam%len(victims)];_packet(sim,u,v,1);sim.buff(v,'mr',-4)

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
