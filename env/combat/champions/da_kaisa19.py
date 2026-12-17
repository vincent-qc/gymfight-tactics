"""Kai'Sa: editable initial combat hypothesis, not client-certified."""
from env.combat.behavior import cast_plan, attack_plan, distance, value
CHAMPION_ID = 'DA_Kaisa19'
PLAN = {'cast': [{'kind': 'buff',
           'stat': 'as',
           'values': [0.3, 0.45, 0.6],
           'targets': 'self',
           'duration': 6,
           'scaling': 'flat',
           'enabled': True}],
 'passive': {'every': 3,
             'kind': 'physical',
             'values': [41, 62, 100], 'hits': 3,
             'scaling': 'ad_ratio',
             'terms': [{'values': [35, 53, 85], 'scaling': 'ad_ratio'},
                       {'values': [6, 9, 15], 'scaling': 'ap'}],
             'enabled': True},
 'passive_only': False,
 'cast_seconds': 0,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'mana_lock_seconds': 0,
 'source_cast_seconds': 0,
 'source_lock_seconds': 0,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'ADDamage': [35, 35, 53, 85, 85], 'APDamage': [6, 6, 9, 15, 15]}

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    if u.attacks%3==0:
        for _ in range(3):sim.damage(u,target,value(u, PLAN['passive']),'physical',label='passive')

def on_cast(sim, u, target):
    sim.buff(u,'as',u.base_as*.15)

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
