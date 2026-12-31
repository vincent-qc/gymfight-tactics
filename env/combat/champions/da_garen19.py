"""Garen: editable initial combat hypothesis, not client-certified."""
from env.combat.patch19_2 import apply_spell
from env.combat.behavior import cast_plan, attack_plan, distance
CHAMPION_ID = 'DA_Garen19'
PLAN = {'cast': [{'kind': 'heal',
           'values': [531.0, 591.0, 2556.0],
           'targets': 'self',
           'duration': 4,
           'scaling': 'ap',
           'enabled': True,
           'terms': [{'values': [12.0, 12.0, 12.0], 'scaling': 'hp_percent'},
                     {'values': [375.0, 435.0, 2400.0], 'scaling': 'ap'}],
           'source_calculation': 'Heal'},
          {'kind': 'physical',
           'values': [70.0, 105.0, 2800.0],
           'targets': 'target',
           'radius': 1,
           'hits': 1,
           'scaling': 'ad_ratio',
           'enabled': True}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1.75,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'mana_lock_seconds': 1.75,
 'source_cast_seconds': 1.75,
 'source_lock_seconds': 1.75,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'HealAP': [375, 375, 435, 2400, 2400], 'Damage': [70, 70, 105, 2800, 2800]}
apply_spell(CHAMPION_ID, SOURCE_VARIABLES, PLAN)

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    attack_plan(sim, u, target, PLAN)

def on_cast(sim, u, target):
    from env.combat.behavior import value
    sim.heal(u,.12*u.stat('max_hp')+[375,435,2400][u.star-1]*u.stat('ap')/100,u)
    for v in sim.enemies(u):
        if distance(v.pos,target.pos)<=1:_packet(sim,u,v,1);sim.cc(v,'weaken',4)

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
