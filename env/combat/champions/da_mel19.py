"""Mel: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_attack, on_tick, modify_incoming_damage, on_death, on_kill
CHAMPION_ID = 'DA_Mel19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 2.179,
 'effect_seconds': 0.508,
 'source_lock_seconds': 2.179,
 'estimate': True,
 'limitations': ['Missiles use equal spacing inside remaining exported cast window; travel and '
                 'retarget on death unresolved'],
 'mana_lock_seconds': 2.179,
 'source_cast_seconds': 2.179,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'NumMissiles': [30, 30, 30, 60, 60], 'APDamage': [19, 19, 29, 200, 200]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Fire @NumMissiles@ missiles split between the 3 closest enemies that each deal <magicDamage>@APDamage@&nbsp;(%i:scaleAP%)</magicDamage> magic damage and apply a stack of Blues. For every 3 stacks of Blues, enemies take 5% more damage from this Ability.'

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

def _after(sim,u,delay,fn):
    if delay<=0:
        if u.alive:fn()
    else:sim.later(delay,lambda:fn() if u.alive else None)

def _spacing(count):
    return max(0,PLAN['cast_seconds']-PLAN['effect_seconds'])/max(1,count-1)

def on_start(sim,u):
    sim.buff(u,'mana_regen',2)

def on_cast(sim,u,target):
    choices=sim.nearest(u)[:3]
    count=int(_n(u,'NumMissiles'))
    for i in range(count):
        v=choices[i%len(choices)] if choices else None
        def missile(v=v):
            if not v or not v.alive:return
            key='blues:'+v.uid; stacks=u.champion_state.get(key,0)
            sim.damage(u,v,_ap(u,'APDamage')*(1+.05*(stacks//3)),'magic')
            u.champion_state[key]=stacks+1
        _after(sim,u,_spacing(count)*i,missile)
