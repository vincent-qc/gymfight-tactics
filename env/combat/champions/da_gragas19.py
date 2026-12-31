"""Gragas: editable initial combat hypothesis, not client-certified."""
from env.combat.champions import modify_incoming_damage, on_death, on_kill
from env.combat.patch19_2 import apply_spell
CHAMPION_ID = 'DA_Gragas19'
PLAN = {'cast': [{'kind': 'heal',
           'values': [79.0, 85.0, 93.0],
           'targets': 'self',
           'duration': 4,
           'scaling': 'ap',
           'enabled': True,
           'terms': [{'values': [2.0, 2.0, 2.0], 'scaling': 'hp_percent'},
                     {'values': [60.0, 66.0, 74.0], 'scaling': 'ap'}],
           'source_calculation': 'Heal'},
          {'kind': 'magic',
           'values': [117.0, 137.0, 157.0],
           'targets': 'target',
           'radius': 1,
           'hits': 1,
           'scaling': 'ap',
           'enabled': True,
           'terms': [{'values': [6.0, 6.0, 6.0], 'scaling': 'hp_percent'},
                     {'values': [60.0, 80.0, 100.0], 'scaling': 'ap'}],
           'source_calculation': 'Bonus Damage'}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.701,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'mana_lock_seconds': 5,
 'source_cast_seconds': 0.701,
 'source_lock_seconds': 5,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'HealAP': [60, 60, 66, 74, 74], 'DamageAP': [60, 60, 80, 100, 100]}
apply_spell(CHAMPION_ID, SOURCE_VARIABLES, PLAN)
BOISTEROUS_SECONDS = 5
HEAL_TICK_SECONDS = 0.25

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    if sim.t<u.champion_state.get('boisterous_until',0):_packet(sim,u,target,1,u.champion_state.get('boisterous_multiplier',1))

def on_cast(sim, u, target):
    count = sum(v.star == 3 and 'DA_KDA19' in v.definition['traits'] for v in sim.allies(u))
    multiplier = 1 + .12 * count
    u.champion_state['boisterous_until'] = round(sim.t + BOISTEROUS_SECONDS, 8)
    u.champion_state['boisterous_multiplier'] = multiplier

    def heal_tick():
        if u.alive:
            _packet(sim, u, u, 0, multiplier * HEAL_TICK_SECONDS)

    for tick in range(1, round(BOISTEROUS_SECONDS / HEAL_TICK_SECONDS) + 1):
        sim.later(tick * HEAL_TICK_SECONDS, heal_tick)

def on_tick(sim, u, dt):
    second = int(sim.t)
    if u.champion_state.get('last_second', -1) == second:
        return
    u.champion_state['last_second'] = second


BASE_STATS_OVERRIDES = {}

def _packet(sim, u, target, index, multiplier=1):
    from env.combat.behavior import value
    op = PLAN['cast'][index]
    n = value(u, op) * multiplier
    if op['kind'] == 'heal': return sim.heal(target, n, u)
    if op['kind'] == 'shield': return sim.shield(target, n, op.get('duration', 4))
    return sim.damage(u, target, n, op['kind'])
