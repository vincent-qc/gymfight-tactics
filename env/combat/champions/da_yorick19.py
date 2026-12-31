"""Yorick: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_start, on_attack, on_tick, modify_incoming_damage, on_death, on_kill
from env.combat.patch19_2 import apply_spell
from env.combat.engine import distance
CHAMPION_ID = 'DA_Yorick19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 2.71,
 'effect_seconds': 0.154,
 'source_lock_seconds': 2.71,
 'estimate': True,
 'limitations': ['Zone duration estimated from the remaining cast window.',
                 'Remaining healing follows zone pulses with a prorated last interval.'],
 'mana_lock_seconds': 2.71,
 'source_cast_seconds': 2.71,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'APHeal': [475, 475, 565, 2000, 2000],
 'APDamagePerSecondInZone': [25, 25, 40, 1250, 1250],
 'DamageAmount': [100, 100, 150, 2400, 2400]}
apply_spell(CHAMPION_ID, SOURCE_VARIABLES, PLAN)
ZONE_TICK_SECONDS = 0.25
UPFRONT_HEAL_FRACTION = 0.4
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Play an epic solo, restoring <healing>@APHeal@&nbsp;(%i:scaleAP%) + 8%&nbsp;(%i:scaleHealth%) max Health</healing> and creating a 2 Hex zone that deals <magicDamage>@APDamagePerSecondInZone@&nbsp;(%i:scaleAP%)</magicDamage> magic damage each second to enemies. The final note deals @DamageAmount@&nbsp;(%i:scaleAP%) damage to enemies within and 20% Slows them for 4 seconds.\n\nSlow: Reduce Attack Speed'

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

def _area(sim,u,center,radius):
    return [v for v in sim.enemies(u) if distance(v.pos,center)<=radius]

def _hit(sim,u,target,n,kind='magic',**kwargs):
    if u.alive and target.alive:return sim.damage(u,target,n,kind,**kwargs)
    return 0

def _after(sim,u,delay,fn):
    if delay<=0:
        if u.alive:fn()
    else:sim.later(delay,lambda:fn() if u.alive else None)

def on_cast(sim, u, target):
    duration = max(1, PLAN['cast_seconds'] - PLAN['effect_seconds'])
    total = _ap(u, 'APHeal') + .08 * u.stat('max_hp')
    sim.heal(u, total * UPFRONT_HEAL_FRACTION, u)
    healing_per_second = total * (1 - UPFRONT_HEAL_FRACTION) / duration

    def pulse(seconds):
        sim.heal(u, healing_per_second * seconds, u)
        damage = _ap(u, 'APDamagePerSecondInZone') * seconds
        for v in _area(sim, u, u.pos, 2):
            _hit(sim, u, v, damage)

    elapsed = 0
    while elapsed < duration:
        end = min(duration, elapsed + ZONE_TICK_SECONDS)
        _after(sim, u, end, lambda seconds=end - elapsed: pulse(seconds))
        elapsed = end

    def finale():
        for v in _area(sim,u,u.pos,2):sim.damage(u,v,_ap(u,'DamageAmount'),'magic');sim.cc(v,'slow',4,source=u,magnitude=.2)
    _after(sim,u,duration,finale)
