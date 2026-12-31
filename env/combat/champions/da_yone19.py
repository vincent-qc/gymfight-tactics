"""Yone: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_start, on_attack, on_tick, modify_incoming_damage, on_death, on_kill
from env.combat.behavior import ability_ad_multiplier
from env.combat.trait.da_heartsteel19 import upgraded
CHAMPION_ID = 'DA_Yone19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.666,
 'effect_seconds': 0.381,
 'source_lock_seconds': 0.666,
 'estimate': True,
 'limitations': ['APvsADcomparisonnormalizedtoADratioandAP/100; sourcecomparisonbasisunclear',
                 'Uniformassaultcadenceinterpolated; finalslashmaysharelaststrikeframe'],
 'mana_lock_seconds': 0.666,
 'source_cast_seconds': 0.666,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'NumSpirits': [10, 10, 10, 30, 30],
 'AutoAttackDamage': [58, 58, 87, 130.5, 130.5],
 'PrimaryDamage': [42, 42, 63, 350, 350],
 'SecondaryDamage': [235, 235, 350, 1500, 1500]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Passive: This ability scales Attack Damage or Ability Power, whichever is higher. Attacks deal <physicalDamage>@AutoAttackDamage@%&nbsp;(%i:scaleAD%)</physicalDamage> physical damage.\n\nActive: Rapidly strike the target and up to 2 nearby enemies @NumSpirits@ times, each dealing <physicalDamage>@PrimaryDamage@%&nbsp;(%i:scaleAD%)</physicalDamage> physical damage. After the assault, unleash a massive slash that deals <physicalDamage>@SecondaryDamage@%&nbsp;(%i:scaleAD%)</physicalDamage> physical damage to target.\n\nHeartsteel Upgrade: Casts strike 2 more times and ignore 30% of Armor.'

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _hit(sim,u,target,n,kind='magic',**kwargs):
    if u.alive and target.alive:return sim.damage(u,target,n,kind,**kwargs)
    return 0

def _after(sim,u,delay,fn):
    if delay<=0:
        if u.alive:fn()
    else:sim.later(delay,lambda:fn() if u.alive else None)

def _spacing(count):
    return max(0,PLAN['cast_seconds']-PLAN['effect_seconds'])/max(1,count-1)

def _yone(u,key):
    return _n(u,key)*max(u.stat('ap')/100, ability_ad_multiplier(u))

def on_cast(sim,u,target):
    count=int(_n(u,'NumSpirits'))+(2 if upgraded(sim, u) else 0)
    ignore=.3 if upgraded(sim, u) else 0
    choices=[target]+[v for v in sim.nearest(u) if v is not target][:2]
    for i in range(count):
        _after(sim,u,i*_spacing(count),lambda:[_hit(sim,u,v,_yone(u,'PrimaryDamage'),'physical',armor_ignore=ignore) for v in choices])
    _after(sim,u,max(0,PLAN['cast_seconds']-PLAN['effect_seconds']),lambda:_hit(sim,u,target,_yone(u,'SecondaryDamage'),'physical',armor_ignore=ignore))

def basic_attack(sim,u,target):
    sim.damage(u,target,_yone(u,'AutoAttackDamage'),'physical',label='attack');return True
