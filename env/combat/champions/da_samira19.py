"""Samira: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_attack, on_tick, modify_incoming_damage, on_death, on_kill
from env.combat.behavior import ability_ad_multiplier
CHAMPION_ID = 'DA_Samira19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1.311,
 'effect_seconds': 0.196,
 'source_lock_seconds': 1.311,
 'estimate': True,
 'limitations': ['Critical-hit captivation requires actualcritcallback; notguessed fromRNG',
                 'Bullets uniformwithinexportedwindow; exactshotcadenceunknown'],
 'mana_lock_seconds': 1.311,
 'source_cast_seconds': 1.311,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'DamageAP': [4, 4, 6, 9, 9], 'DamageAD': [31, 31, 47, 70, 70]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Passive: When Samira critically strikes an enemy, they become Captivated for 7 seconds.\n\nActive: Fire 10 bullets at the current target, each dealing @DamageAP@&nbsp;(%i:scaleAP%) + @DamageAD@%&nbsp;(%i:scaleAD%) damage.\n\nCaptivated enemies grant bonuses to Classical champions.'

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

def _ad(u,key):
    return _n(u,key)*ability_ad_multiplier(u)

def _hit(sim,u,target,n,kind='magic',**kwargs):
    if u.alive and target.alive:return sim.damage(u,target,n,kind,**kwargs)
    return 0

def _after(sim,u,delay,fn):
    if delay<=0:
        if u.alive:fn()
    else:sim.later(delay,lambda:fn() if u.alive else None)

def _spacing(count):
    return max(0,PLAN['cast_seconds']-PLAN['effect_seconds'])/max(1,count-1)

def on_start(sim,u):
    sim.buff(u,'mana_regen',2)

def on_cast(sim,u,target):
    for i in range(10):_after(sim,u,i*_spacing(10),lambda: _hit(sim,u,target,_ap(u,'DamageAP')+_ad(u,'DamageAD'),'physical'))

def on_critical(sim,u,target):
    if target.alive:sim.cc(target,'captivated',7)
