"""Yasuo: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.engine import distance, neighbors
from env.combat.behavior import ability_ad_multiplier
CHAMPION_ID = 'DA_Yasuo19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.783,
 'effect_seconds': 0.235,
 'source_lock_seconds': 0.783,
 'estimate': True,
 'limitations': ['Airbornetime0.5s andlinegeometryapproximate'],
 'mana_lock_seconds': 0.783,
 'source_cast_seconds': 0.783,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'AOEHexRadius': [1, 1, 1, 2, 2],
 'SlashDamageAD': [180, 180, 270, 1400, 1400],
 'UltDamageAD': [400, 400, 600, 2500, 2500],
 'UltDamageAOEAD': [180, 180, 270, 2000, 2000],
 'UltDamageAOEAP': [30, 30, 45, 200, 200]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Dash and thrust forward, dealing <physicalDamage>@SlashDamageAD@%&nbsp;(%i:scaleAD%)</physicalDamage> physical damage to enemies in a line.\n\nEvery 3rd cast, knock up the target and deal <physicalDamage>@UltDamageAD@%&nbsp;(%i:scaleAD%)</physicalDamage> physical damage. Then slam them down, dealing <physicalDamage>@UltDamageAOEAD@%&nbsp;(%i:scaleAD%) + @UltDamageAOEAP@&nbsp;(%i:scaleAP%)</physicalDamage> physical damage to enemies within @AOEHexRadius@ Hex.'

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
    pass

def on_cast(sim,u,target):
    if u.casts%3:
        for v in _line(sim,u,target):sim.damage(u,v,_ad(u,'SlashDamageAD'),'physical')
    else:
        sim.cc(target,'stun',.5);sim.damage(u,target,_ad(u,'UltDamageAD'),'physical')
        for v in _area(sim,u,target.pos,int(_n(u,'AOEHexRadius'))):sim.damage(u,v,_ad(u,'UltDamageAOEAD')+_ap(u,'UltDamageAOEAP'),'physical')
    _dash(sim,u,target.pos)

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
