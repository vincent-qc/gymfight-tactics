"""Kennen: editable initial combat hypothesis, not client-certified."""
from env.combat.behavior import cast_plan, attack_plan, distance
CHAMPION_ID = 'DA_Kennen19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': True,
 'cast_seconds': 0,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'mana_lock_seconds': 0,
 'source_cast_seconds': 0,
 'source_lock_seconds': 0,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'APDR': [6, 6, 9, 14, 14], 'Damage': [12, 12, 18, 30, 30]}

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    attack_plan(sim, u, target, PLAN)

def on_cast(sim, u, target):
    cast_plan(sim, u, target, PLAN)

def on_tick(sim, u, dt):
    second = int(sim.t)
    # Only completed seconds trigger a zap, even with an adjacent starting target.
    if u.champion_state.get('last_second', 0) == second:
        return
    u.champion_state['last_second'] = second
    damage = [12, 18, 30][u.star - 1]
    for v in sim.enemies(u):
        if distance(v.pos, u.pos) <= 1:
            sim.damage(u, v, damage * u.stat('ap') / 100, 'magic', label='passive')

def modify_incoming_damage(sim, u, amount):
    return max(0, amount - (7 + [6,9,14][u.star-1]*u.stat('ap')/100))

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
