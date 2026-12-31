"""Zac: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_start, on_attack, on_tick, modify_incoming_damage, on_death, on_kill
from env.combat.patch19_2 import apply_spell
from env.combat.engine import distance, neighbors
CHAMPION_ID = 'DA_Zac19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 2,
 'effect_seconds': 2,
 'source_lock_seconds': 2,
 'estimate': True,
 'limitations': ['Three-star charge ends before the fixed impact time.',
                 'Knockup uses the combat stun status.'],
 'mana_lock_seconds': 2,
 'source_cast_seconds': 2,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'ChargeDuration': [2, 2, 2, 1, 1],
 'Durability': [15, 15, 15, 50, 50],
 'HealAP': [475, 475, 525, 2500, 2500],
 'DamageAP': [250, 250, 375, 3500, 3500]}
apply_spell(CHAMPION_ID, SOURCE_VARIABLES, PLAN)
HEAL_TICK_SECONDS = 0.25
INITIAL_HEAL_FRACTION = 0.4
IMPACT_RADIUS = (1, 1, 2)
KNOCKUP_SECONDS = (0.5, 0.5, 4)
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Charge up for @ChargeDuration@ seconds, gaining @Durability@% Durability and healing for <healing>12%&nbsp;(%i:scaleHealth%) max Health + @HealAP@&nbsp;(%i:scaleAP%)</healing>. Then leap and crash on the target, dealing <magicDamage>@DamageAP@&nbsp;(%i:scaleAP%)</magicDamage> magic damage to adjacent enemies and briefly knocking them up.'

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

def _area(sim,u,center,radius):
    return [v for v in sim.enemies(u) if distance(v.pos,center)<=radius]

def _dash(sim,u,center):
    occupied={v.pos for v in sim.units if v.alive and v is not u}
    choices=[p for p in neighbors(center) if p not in occupied]
    if choices:
        old=u.pos;u.pos=min(choices,key=lambda p:(distance(u.pos,p),p));sim.emit('move',u,position=list(u.pos),previous=list(old))

def _after(sim,u,delay,fn):
    if delay<=0:
        if u.alive:fn()
    else:sim.later(delay,lambda:fn() if u.alive else None)

def on_cast(sim, u, target):
    for v in _area(sim, u, target.pos, IMPACT_RADIUS[u.star - 1]):
        sim.damage(u, v, _ap(u, 'DamageAP'), 'magic')
        sim.cc(v, 'stun', KNOCKUP_SECONDS[u.star - 1], source=u)
    _dash(sim, u, target.pos)

def on_cast_start(sim, u, target):
    duration = _n(u, 'ChargeDuration')
    sim.buff(u, 'durability', _n(u, 'Durability') / 100, duration)

def on_cast_committed(sim, u, target):
    duration = _n(u, 'ChargeDuration')
    total = _ap(u, 'HealAP') + .12 * u.stat('max_hp')
    sim.heal(u, total * INITIAL_HEAL_FRACTION, u)
    ticks = round(duration / HEAL_TICK_SECONDS)
    per_tick = total * (1 - INITIAL_HEAL_FRACTION) / ticks
    for i in range(1, ticks + 1):
        _after(sim, u, i * HEAL_TICK_SECONDS, lambda: sim.heal(u, per_tick, u))
