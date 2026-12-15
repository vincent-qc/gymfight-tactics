"""Galio: editable initial combat hypothesis, not client-certified."""
from env.combat.behavior import cast_plan, attack_plan, distance
CHAMPION_ID = 'DA_Galio19'
PLAN = {'cast': [{'kind': 'shield',
           'values': [410.0, 460.0, 660.0],
           'targets': 'self',
           'duration': 4,
           'scaling': 'ap',
           'enabled': True,
           'terms': [{'values': [10.0, 10.0, 10.0], 'scaling': 'hp_percent'},
                     {'values': [300.0, 350.0, 550.0], 'scaling': 'ap'}],
           'source_calculation': 'Shield'},
          {'kind': 'magic',
           'values': [120.0, 180.0, 300.0],
           'targets': 'target',
           'radius': 1,
           'hits': 1,
           'scaling': 'ap',
           'enabled': True},
          {'kind': 'stun',
           'values': [1, 1, 1],
           'targets': 'area',
           'radius': 1,
           'scaling': 'flat',
           'origin': 'legacy_range_based',
           'enabled': True}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1.593,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'effect_seconds': 0.332,
 'mana_lock_seconds': 4,
 'source_cast_seconds': 1.593,
 'source_lock_seconds': 4,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'ShieldAP': [300, 300, 350, 550, 550], 'Damage': [120, 120, 180, 300, 300]}

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    attack_plan(sim, u, target, PLAN)

def on_cast(sim, u, target):
    _packet(sim,u,u,0)
    v=max(sim.enemies(u),key=lambda x:(x.damage,x.uid),default=None)
    if v:_packet(sim,u,v,1);sim.cc(v,'stun',1)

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
