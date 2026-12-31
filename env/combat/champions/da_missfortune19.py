"""Miss Fortune: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_attack, on_tick, modify_incoming_damage, on_death, on_kill
from env.combat.engine import distance
from env.combat.behavior import ability_ad_multiplier
CHAMPION_ID = 'DA_MissFortune19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1.049,
 'effect_seconds': 0.286,
 'source_lock_seconds': 1.049,
 'estimate': True,
 'limitations': ['Bounce path uses cyclic nearest enemies; no exact projectile/line collision'],
 'mana_lock_seconds': 1.049,
 'source_cast_seconds': 1.049,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'DamageAmountPhysical': [150, 150, 225, 1337, 1337], 'DamageAmountMagic': [15, 15, 25, 908, 908]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Fire a pinball towards the target, dealing <physicalDamage>@DamageAmountPhysical@%&nbsp;(%i:scaleAD%) + @DamageAmountMagic@&nbsp;(%i:scaleAP%)</physicalDamage> physical damage. After hitting an enemy, it continues bouncing until damaging enemies 12 times, reducing its damage by 30% each hit. (Minimum damage: 20%)'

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
    last={'uid':None,'position':target.pos}
    for i in range(12):
        def bounce(i=i):
            choices=sim.nearest(u)
            if not choices:return
            if i==0 and target in choices:v=target
            else:
                alternatives=[v for v in choices if v.uid!=last['uid']]
                v=min(alternatives or choices,key=lambda v:(distance(v.pos,last['position']),v.uid))
            n=(_ad(u,'DamageAmountPhysical')+_ap(u,'DamageAmountMagic'))*max(.2,.7**i)
            sim.damage(u,v,n,'physical');last.update(uid=v.uid,position=v.pos)
        _after(sim,u,_spacing(12)*i,bounce)
