"""Alistar: editable initial combat hypothesis, not client-certified."""
from env.combat.behavior import cast_plan, attack_plan, distance
CHAMPION_ID = 'DA_Alistar19'
PLAN = {'cast': [{'kind': 'heal',
           'values': [285.0, 320.0, 2000.0],
           'targets': 'self',
           'duration': 4,
           'scaling': 'ap',
           'enabled': True},
          {'kind': 'magic',
           'values': [100.0, 150.0, 2500.0],
           'targets': 'area',
           'radius': 1,
           'hits': 1,
           'scaling': 'ap',
           'origin': 'legacy_range_based',
           'enabled': True},
          {'kind': 'stun',
           'values': [1.5, 1.75, 8],
           'targets': 'area',
           'radius': 1,
           'scaling': 'flat',
           'origin': 'legacy_range_based',
           'enabled': True}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1.15,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'effect_seconds': 0.627,
 'mana_lock_seconds': 1.15,
 'source_cast_seconds': 1.15,
 'source_lock_seconds': 1.15,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'StunDuration': [1.5, 1.5, 1.75, 8, 8],
 'HealAP': [285, 285, 320, 2000, 2000],
 'Damage': [100, 100, 150, 2500, 2500]}

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    attack_plan(sim, u, target, PLAN)

def on_cast(sim, u, target):
    _packet(sim,u,u,0,1+(1-u.hp/u.stat('max_hp')))
    for v in list(sim.enemies(u)):
        if distance(v.pos,target.pos)<=3:
            _packet(sim,u,v,1);sim.cc(v,'stun',SOURCE_VARIABLES['StunDuration'][u.star])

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
