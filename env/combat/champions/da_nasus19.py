"""Nasus: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_start, on_attack, on_tick, modify_incoming_damage, on_death, on_kill
from env.combat.engine import distance
CHAMPION_ID = 'DA_Nasus19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 2.007,
 'effect_seconds': 0.181,
 'source_lock_seconds': 2.007,
 'estimate': True,
 'limitations': ['Field follows Nasus; stationary-vs-following ownership not explicit; Classical '
                 'bonus delegatedtrait'],
 'mana_lock_seconds': 2.007,
 'source_cast_seconds': 2.007,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'SelfHPSAP': [100, 100, 130, 225, 225],
 'HealPerSecondAP': [20, 20, 30, 50, 50],
 'DamagePerSecondAP': [30, 30, 45, 70, 70]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Create a magnificent 2 hex field that lasts 5 seconds. While active, heal @SelfHPSAP@&nbsp;(%i:scaleAP%) each second and allies within the field heal @HealPerSecondAP@&nbsp;(%i:scaleAP%). Enemies take <magicDamage>@DamagePerSecondAP@&nbsp;(%i:scaleAP%)</magicDamage> magic damage and are Captivated if they have less max Health than Nasus.\n\nCaptivated enemies grant bonuses to Classical champions.'

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

def _area(sim,u,center,radius):
    return [v for v in sim.enemies(u) if distance(v.pos,center)<=radius]

FIELD_INTERVAL = .5
FIELD_DURATION = 5


def on_cast(sim, u, target):
    def field():
        center = u.pos
        if not u.alive:
            return
        sim.heal(u, _ap(u, 'SelfHPSAP') * FIELD_INTERVAL, u)
        for ally in sim.allies(u):
            if ally is not u and distance(ally.pos, center) <= 2:
                sim.heal(ally, _ap(u, 'HealPerSecondAP') * FIELD_INTERVAL, u)
        for v in _area(sim, u, center, 2):
            sim.damage(u, v, _ap(u, 'DamagePerSecondAP') * FIELD_INTERVAL, 'magic')
            if v.stat('max_hp') < u.stat('max_hp'):
                sim.cc(v, 'captivated', .55)

    for i in range(1, round(FIELD_DURATION / FIELD_INTERVAL) + 1):
        sim.later(i * FIELD_INTERVAL, field)
