"""Miss Fortune: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.engine import distance, neighbors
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

def _base_as(u):
    return getattr(u,'base_as',u.stats['as'])

def _area(sim,u,center,radius):
    return [v for v in sim.enemies(u) if distance(v.pos,center)<=radius]

def _line(sim,u,target):
    span=distance(u.pos,target.pos)
    return [v for v in sim.enemies(u) if distance(u.pos,v.pos)+distance(v.pos,target.pos)<=span+1]

def _dash(sim,u,center):
    occupied={v.pos for v in sim.units if v.alive and v is not u}
    choices=[p for p in neighbors(center) if p not in occupied]
    if choices:
        old=u.pos;u.pos=min(choices,key=lambda p:(distance(u.pos,p),p));sim.emit('move',u,position=list(u.pos),previous=list(old))

def _hit(sim,u,target,n,kind='magic',**kwargs):
    if u.alive and target.alive:return sim.damage(u,target,n,kind,**kwargs)
    return 0

def _after(sim,u,delay,fn):
    if delay<=0:
        if u.alive:fn()
    else:sim.later(delay,lambda:fn() if u.alive else None)

def _spacing(count):
    return max(0,PLAN['cast_seconds']-PLAN['effect_seconds'])/max(1,count-1)

def _period(u,key,period,dt):
    elapsed=u.champion_state.get(key,0)+dt
    if elapsed+1e-8>=period:
        u.champion_state[key]=elapsed-period;return True
    u.champion_state[key]=elapsed;return False

def _mana(sim,u,n,reason):
    sim.gain_mana(u,n,u,reason=reason,ignore_lock=(reason=='qiyana_blue'))

def _upgrade(sim,u,name):
    tid={'heartsteel':'DA_Heartsteel19','edm':'DA_EDM19'}[name]
    state=getattr(sim,'active_traits',[{},{}])[u.team].get(tid,{})
    return bool(u.champion_state.get(name+'_upgrade') or u.traits_state.get(name+'_upgrade') or u.cid in state.get('upgraded_champions',[]))

def _execute(sim,u,v):
    return sim.execute(u,v)

def on_start(sim,u):
    sim.buff(u,'mana_regen',2)

def on_cast(sim,u,target):
    last={'uid':None,'position':target.pos}
    for i in range(12):
        def bounce(i=i):
            choices=sim.enemies(u)
            if not choices:return
            if i==0 and target.alive:v=target
            else:
                alternatives=[v for v in choices if v.uid!=last['uid']]
                v=min(alternatives or choices,key=lambda v:(distance(v.pos,last['position']),v.uid))
            n=(_ad(u,'DamageAmountPhysical')+_ap(u,'DamageAmountMagic'))*max(.2,.7**i)
            sim.damage(u,v,n,'physical');last.update(uid=v.uid,position=v.pos)
        _after(sim,u,_spacing(12)*i,bounce)

def on_attack(sim,u,target):
    pass

def on_tick(sim,u,dt):
    pass

def modify_incoming_damage(sim,u,amount):
    return amount

def on_death(sim,u):
    return False

def on_kill(sim,u,target):
    pass
