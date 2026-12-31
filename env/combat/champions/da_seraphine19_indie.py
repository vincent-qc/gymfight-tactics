"""Seraphine: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_attack, on_tick, modify_incoming_damage, on_death, on_kill
from env.combat.patch19_2 import apply_spell
CHAMPION_ID = 'DA_Seraphine19_Indie'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.914,
 'effect_seconds': 0.257,
 'source_lock_seconds': 0.914,
 'estimate': True,
 'limitations': ['RisingStar/Superstar upgrade note values/ownership not exported; disabled '
                 'ratherthan fullbasepacketstoallenemies'],
 'mana_lock_seconds': 0.914,
 'source_cast_seconds': 0.914,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {}
apply_spell(CHAMPION_ID, SOURCE_VARIABLES, PLAN)
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Indie:  Release a stream of notes at the target while posing for the fans, dealing   550/825/1160  magic damage over 2.5 seconds.   Rising Star: Release bonus notes at nearby enemies.    Superstar: Toss high notes at every enemy.'

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

def _hit(sim,u,target,n,kind='magic',**kwargs):
    if u.alive and target.alive:return sim.damage(u,target,n,kind,**kwargs)
    return 0

def _after(sim,u,delay,fn):
    if delay<=0:
        if u.alive:fn()
    else:sim.later(delay,lambda:fn() if u.alive else None)

def on_start(sim,u):
    sim.buff(u,'mana_regen',2)

def on_cast(sim,u,target):
    for i in range(5):_after(sim,u,(i+1)*.5,lambda: _hit(sim,u,target,_ap(u,'DamageAP')/5,'magic'))
