"""Akali: editable initial combat hypothesis, not client-certified."""
from env.combat.behavior import cast_plan, attack_plan, distance
from env.combat.projectiles import relocate
from env.lib.hex import neighbors
CHAMPION_ID = 'DA_Akali_TrueDamage19'
PLAN = {'cast': [{'kind': 'magic',
           'values': [550.0, 835.0, 9999.0],
           'targets': 'target',
           'radius': 1,
           'hits': 1,
           'scaling': 'ap',
           'enabled': True},
          {'kind': 'magic',
           'values': [560.0, 875.0, 9999.0],
           'targets': 'area',
           'radius': 2,
           'hits': 1,
           'scaling': 'ap',
           'origin': 'legacy_range_based',
           'enabled': True}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.998,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'effect_seconds': 0.042,
 'mana_lock_seconds': 2.042,
 'source_cast_seconds': 0.998,
 'source_lock_seconds': 2.042,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'ASideTakedownHealthReward': [1, 1, 1, 10, 10],
 'ShroudHexRadius': [2, 2, 2, 8, 8],
 'SlashTotalDamage': [550, 550, 835, 9999, 9999],
 'ExplosionDamage': [560, 560, 875, 9999, 9999]}

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    attack_plan(sim, u, target, PLAN)

def on_cast_start(sim, u, target):
    duration = PLAN['cast_seconds']
    sim.buff(u, 'durability', .3, duration)
    sim.cc(u, 'attack_untargetable', duration)


def on_cast(sim, u, target):
    _packet(sim, u, target, 0, 1.5 if 'Tank' in target.definition['role_source'] else 1)
    start = u.pos
    for pos in sorted(neighbors(target.pos), key=lambda p: (-distance(start, p), p)):
        if distance(start, pos) > distance(start, target.pos) and relocate(sim, u, pos, 'akali_blink'):
            break
    victims = [v for v in sim.nearest(u) if distance(v.pos, target.pos) <= SOURCE_VARIABLES['ShroudHexRadius'][u.star]]
    for v in victims:
        _packet(sim, u, v, 1, 1 / len(victims))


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
