"""Lulu: editable initial combat hypothesis, not client-certified."""
from env.combat.champions import modify_incoming_damage, on_death, on_kill
from env.combat.behavior import attack_plan, distance
CHAMPION_ID = 'DA_Lulu19'
PLAN = {'cast': [{'kind': 'magic',
           'values': [20.0, 30.0, 45.0],
           'targets': 'target',
           'radius': 1,
           'hits': 1,
           'scaling': 'ap',
           'enabled': True},
          {'kind': 'heal',
           'values': [175.0, 260.0, 395.0],
           'targets': 'allies',
           'duration': 4,
           'count': 2,
           'scaling': 'ap',
           'enabled': True}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'effect_seconds': 0.305,
 'mana_lock_seconds': 1,
 'source_cast_seconds': 1,
 'source_lock_seconds': 1,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'WhimsyASAP': [45, 45, 55, 65, 65],
 'WhimsyMagicDamageBonus': [20, 20, 30, 45, 45],
 'WildGrowthHealth': [175, 175, 260, 395, 395],
 'WildGrowthPerTickDamage': [20, 20, 30, 45, 45]}

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    attack_plan(sim, u, target, PLAN)

def on_cast(sim, u, target):
    allies=sorted(sim.allies(u),key=lambda v:(v.hp/v.stat('max_hp'),v.uid))
    if not allies:return
    v=allies[0]
    if u.casts%2==1:
        bonus = (35 + SOURCE_VARIABLES['WhimsyASAP'][u.star] * u.stat('ap') / 100) * v.base_as / 100
        for duration in range(1, 6):
            sim.buff(v, 'as', bonus / 5, duration)
        v.champion_state['lulu_onhit_until'] = round(sim.t + 5, 8)
        v.champion_state['lulu_onhit_value'] = SOURCE_VARIABLES['WhimsyMagicDamageBonus'][u.star] * u.stat('ap') / 100
    else:
        gain = SOURCE_VARIABLES['WildGrowthHealth'][u.star] * u.stat('ap') / 100
        sim.grant_max_health(v, gain, 5)
        for tick in range(1,6):
            def pulse():
                if v.alive:
                    for enemy in sim.enemies(v):
                        if distance(v.pos,enemy.pos)<=1:sim.damage(u,enemy,[20,30,45][u.star-1]*u.stat('ap')/100,'magic')
            sim.later(tick,pulse)

def on_tick(sim, u, dt):
    second = int(sim.t)
    if u.champion_state.get('last_second', -1) == second:
        return
    u.champion_state['last_second'] = second

BASE_STATS_OVERRIDES = {}
