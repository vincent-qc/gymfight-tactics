"""Jinx: editable initial combat hypothesis, not client-certified."""
from env.combat.patch19_2 import apply_spell
from env.combat.behavior import cast_plan, attack_plan, distance
CHAMPION_ID = 'DA_Jinx19'
PLAN = {'cast': [{'kind': 'physical',
           'values': [49.0, 74.0, 380.0],
           'targets': 'target',
           'radius': 1,
           'hits': 8,
           'scaling': 'ad_ratio',
           'terms': [{'values': [43, 65, 350], 'scaling': 'ad_ratio'},
                     {'values': [6, 9, 30], 'scaling': 'ap'}],
           'enabled': True}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 2.244,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'effect_seconds': 0.561,
 'mana_lock_seconds': 2.244,
 'source_cast_seconds': 2.244,
 'source_lock_seconds': 2.244,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'DamagePerMissileAD': [43, 43, 65, 350, 350], 'DamagePerMissileAP': [6, 6, 9, 30, 30]}
apply_spell(CHAMPION_ID, SOURCE_VARIABLES, PLAN)

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    attack_plan(sim, u, target, PLAN)

def on_cast(sim, u, target):
    # Count complete 35% increments, allowing for roundoff at exact boundaries.
    bonus_as = max(0., u.stat('as') / u.base_as - 1)
    count = int(u.champion_state.get('missile_count', 16 + int((bonus_as + 1e-9) / .35)))
    for i in range(max(0,count)):
        def missile():
            if u.alive:
                targets=sim.nearest(u)
                if targets:_packet(sim,u,targets[0],0)
        if i==0:missile()
        else:sim.later(i*.1,missile)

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
