"""Xayah: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_attack, on_tick, modify_incoming_damage, on_death, on_kill
from env.combat.behavior import ability_ad_multiplier
CHAMPION_ID = 'DA_Xayah19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 2.123,
 'effect_seconds': 0.247,
 'source_lock_seconds': 2.123,
 'estimate': True,
 'limitations': ['Feathercadenceinterpolatedinsidecastwindow'],
 'mana_lock_seconds': 2.123,
 'source_cast_seconds': 2.123,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'NumFeathers': [30, 30, 30, 60, 60],
 'FeatherDamageBase': [23, 23, 35, 150, 150],
 'FeatherDamageAP': [3, 3, 5, 16, 16]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Summon @NumFeathers@ feathers that strike the target, each dealing <physicalDamage>@FeatherDamageBase@%&nbsp;(%i:scaleAD%) + @FeatherDamageAP@&nbsp;(%i:scaleAP%)</physicalDamage> physical damage and reducing Armor by 1.'

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

def _ad(u,key):
    return _n(u,key)*ability_ad_multiplier(u)

def _after(sim,u,delay,fn):
    if delay<=0:
        if u.alive:fn()
    else:sim.later(delay,lambda:fn() if u.alive else None)

def _spacing(count):
    return max(0,PLAN['cast_seconds']-PLAN['effect_seconds'])/max(1,count-1)

def on_start(sim,u):
    sim.buff(u,'mana_regen',2)

def on_cast(sim,u,target):
    count=int(_n(u,'NumFeathers'))
    for i in range(count):
        def feather():
            if target.alive:
                sim.damage(u,target,_ad(u,'FeatherDamageBase')+_ap(u,'FeatherDamageAP'),'physical');sim.buff(target,'armor',-1)
        _after(sim,u,i*_spacing(count),feather)
