"""Ziggs: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.patch19_2 import apply_spell
from env.combat.engine import distance, neighbors
CHAMPION_ID = 'DA_Ziggs19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.8,
 'effect_seconds': 0.8,
 'source_lock_seconds': 0.8,
 'estimate': True,
 'limitations': ['Projectiletravelnotseparatedfromcastdelay; noexportedhitSeconds'],
 'mana_lock_seconds': 0.8,
 'source_cast_seconds': 0.8,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'AADamageAP': [37, 37, 56, 84, 84],
 'InitialDamage': [155, 155, 235, 355, 355],
 'SecondaryDamageAP': [70, 70, 105, 160, 160]}
apply_spell(CHAMPION_ID, SOURCE_VARIABLES, PLAN)
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Passive: Attacks deal @AADamageAP@&nbsp;(%i:scaleAP%) bonus magic damage.\n\nActive: Throw a bomb at the target that deals <magicDamage>@InitialDamage@&nbsp;(%i:scaleAP%)</magicDamage> magic damage to them and <magicDamage>@SecondaryDamageAP@&nbsp;(%i:scaleAP%)</magicDamage> magic damage to adjacent enemies.'

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

def _ad(u,key):
    return _n(u,key)*u.stat('ad')/100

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
    pass

def on_cast(sim,u,target):
    sim.damage(u,target,_ap(u,'InitialDamage'),'magic')
    for v in _area(sim,u,target.pos,1):
        if v is not target:sim.damage(u,v,_ap(u,'SecondaryDamageAP'),'magic')

def on_attack(sim,u,target):
    sim.damage(u,target,_ap(u,'AADamageAP'),'magic',label='passive')

def on_tick(sim,u,dt):
    pass

def modify_incoming_damage(sim,u,amount):
    return amount

def on_death(sim,u):
    return False

def on_kill(sim,u,target):
    pass
