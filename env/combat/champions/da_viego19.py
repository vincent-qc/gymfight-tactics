"""Viego: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_start, on_attack, modify_incoming_damage, on_death
from env.combat.behavior import ability_ad_multiplier
CHAMPION_ID = 'DA_Viego19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1.832,
 'effect_seconds': 1.058,
 'source_lock_seconds': 1.832,
 'estimate': True,
 'limitations': ['Assists/takedownsnotallkills requireassisttracking; currenthookonlyownkills',
                 'Swordarrivalcadenceinterpolated'],
 'mana_lock_seconds': 1.832,
 'source_cast_seconds': 1.832,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'DamagePerSwordAD': [26, 26, 40, 63, 63], 'DamagePerSwordAP': [3, 3, 5, 7, 7]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Summon 10 swords around the target. After a brief delay, impale them, dealing <physicalDamage>@DamagePerSwordAD@%&nbsp;(%i:scaleAD%) + @DamagePerSwordAP@&nbsp;(%i:scaleAP%)</physicalDamage> physical damage per sword.\n\nEvery 8 takedowns, gain a permanent sword.'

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

def on_cast(sim,u,target):
    count=10+int(u.champion_state.get('permanent_swords',0))
    for i in range(count):_after(sim,u,i*_spacing(count),lambda:_hit(sim,u,target,_ad(u,'DamagePerSwordAD')+_ap(u,'DamagePerSwordAP'),'physical'))

def on_tick(sim,u,dt):
    for v in sim.units:
        if v.team!=u.team and not v.alive and u.uid in v.kernel_state.get('damage_contributors',{}):
            _takedown(u,v)

def on_kill(sim,u,target):
    _takedown(u,target)

def _takedown(u,target):
    key='viego_takedown:'+target.uid
    if u.champion_state.get(key):return
    u.champion_state[key]=True
    u.champion_state['takedowns']=u.champion_state.get('takedowns',0)+1
    if u.champion_state['takedowns']%8==0:
        u.champion_state['permanent_swords']=u.champion_state.get('permanent_swords',0)+1
