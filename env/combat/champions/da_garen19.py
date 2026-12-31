"""Garen: editable initial combat hypothesis, not client-certified."""
from env.combat.champions import modify_incoming_damage, on_death, on_kill
from env.combat.patch19_2 import apply_spell
from env.combat.behavior import attack_plan, distance, value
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
 'limitations': ['Healing is assumed to begin at cast start and tick every 0.1 seconds. '
                 'Wave impact time and targeting geometry are estimates.'],
 'mana_lock_seconds': 1.75,
 'source_cast_seconds': 1.75,
 'source_lock_seconds': 1.75,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'HealAP': [375, 375, 435, 2400, 2400], 'Damage': [70, 70, 105, 2800, 2800]}
apply_spell(CHAMPION_ID, SOURCE_VARIABLES, PLAN)
INITIAL_HEAL_FRACTION = .30
HEAL_DURATION = .9
HEAL_TICKS = 9

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    attack_plan(sim, u, target, PLAN)

def on_cast_committed(sim, u, target):
    total = value(u, PLAN['cast'][0])
    sim.heal(u, total * INITIAL_HEAL_FRACTION, u)
    per_tick = total * (1 - INITIAL_HEAL_FRACTION) / HEAL_TICKS
    for i in range(1, HEAL_TICKS + 1):
        sim.later(i * HEAL_DURATION / HEAL_TICKS, lambda: sim.heal(u, per_tick, u))


def on_cast(sim, u, target):
    damage = value(u, PLAN['cast'][1])
    for v in sim.enemies(u):
        if distance(v.pos, target.pos) <= 1:
            sim.damage(u, v, damage, 'physical')
            sim.cc(v, 'weaken', 4)

def on_tick(sim, u, dt):
    second = int(sim.t)
    if u.champion_state.get('last_second', -1) == second:
        return
    u.champion_state['last_second'] = second


BASE_STATS_OVERRIDES = {}
