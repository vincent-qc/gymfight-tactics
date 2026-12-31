"""Varus: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.trait.da_encore19 import projectile_damage
from env.combat.engine import distance, neighbors
from env.combat.behavior import ability_ad_multiplier
CHAMPION_ID = 'DA_Varus19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1,
 'effect_seconds': 0.428,
 'source_lock_seconds': 1,
 'estimate': True,
 'limitations': ['Source20%slow requiresper-statusmagnitude kernel currentlyfixed30%; reported '
                 'ratherthanfalselyclaimcorrect'],
 'mana_lock_seconds': 1,
 'source_cast_seconds': 1,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'DamageAP': [30, 30, 45, 70, 70], 'DamageAD': [245, 245, 370, 590, 590]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Fire a hail of arrows, dealing <physicalDamage>@DamageAP@&nbsp;(%i:scaleAP%) + @DamageAD@%&nbsp;(%i:scaleAD%)</physicalDamage> physical damage to the target and 50% of @DamageAP@&nbsp;(%i:scaleAP%) + @DamageAD@%&nbsp;(%i:scaleAD%) damage to adjacent enemies. 20% Slow them for 4 seconds.\n\nSlow: Reduce Attack Speed'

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
    if u.alive and target.alive:return projectile_damage(sim,u,target,n,kind,**kwargs)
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
    n=_ad(u,'DamageAD')+_ap(u,'DamageAP')
    for v in _area(sim,u,target.pos,1):
        projectile_damage(sim,u,v,n if v is target else n*.5,'physical');sim.cc(v,'slow',4,source=u,magnitude=.2)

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
