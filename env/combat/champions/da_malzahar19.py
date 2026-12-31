"""Malzahar: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_attack, on_tick, modify_incoming_damage, on_death, on_kill
from env.combat.engine import distance
CHAMPION_ID = 'DA_Malzahar19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 2.469,
 'effect_seconds': 0.352,
 'source_lock_seconds': 2.469,
 'estimate': True,
 'limitations': ['First tick at first exported effect; pulse interpolation every0.5s; exact '
                 'beam/projectile collision unverified'],
 'mana_lock_seconds': 2.469,
 'source_cast_seconds': 2.469,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'DamageAP': [275, 275, 415, 660, 660], 'SecondaryDamageAP': [36, 36, 54, 86, 86]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Fire a beam at the target for 2 seconds, dealing <magicDamage>@DamageAP@&nbsp;(%i:scaleAP%)</magicDamage> magic damage. The energy rhythmically explodes 4 times, 30% Shredding enemies in a 1 hex area for 4 seconds, and dealing <magicDamage>@SecondaryDamageAP@&nbsp;(%i:scaleAP%)</magicDamage> magic damage each time.\n\nShred: reduce Magic Resist'

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

def _area(sim,u,center,radius):
    return [v for v in sim.enemies(u) if distance(v.pos,center)<=radius]

def _after(sim,u,delay,fn):
    if delay<=0:
        if u.alive:fn()
    else:sim.later(delay,lambda:fn() if u.alive else None)

def on_start(sim,u):
    sim.buff(u,'mana_regen',2)

def on_cast(sim,u,target):
    for i in range(4):
        def pulse():
            if target.alive:
                sim.damage(u, target, _ap(u,'DamageAP')/4, 'magic')
                for v in _area(sim,u,target.pos,1):
                    sim.cc(v,'shred',4)
                    sim.damage(u,v,_ap(u,'SecondaryDamageAP'),'magic')
        _after(sim,u,(i+1)*.5,pulse)
