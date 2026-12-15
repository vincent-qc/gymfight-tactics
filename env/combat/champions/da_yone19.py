"""Yone: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.engine import distance, neighbors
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

def _yone(u,key):
    return _n(u,key)/100*max(u.stat('ap'),u.stat('ad'))

def on_start(sim,u):
    pass

def on_cast(sim,u,target):
    count=int(_n(u,'NumSpirits'))+(2 if _upgrade(sim,u,'heartsteel') else 0)
    ignore=.3 if _upgrade(sim,u,'heartsteel') else 0
    choices=[target]+[v for v in sim.nearest(u) if v is not target][:2]
    for i in range(count):
        _after(sim,u,i*_spacing(count),lambda:[_hit(sim,u,v,_yone(u,'PrimaryDamage'),'physical',armor_ignore=ignore) for v in choices])
    _after(sim,u,max(0,PLAN['cast_seconds']-PLAN['effect_seconds']),lambda:_hit(sim,u,target,_yone(u,'SecondaryDamage'),'physical',armor_ignore=ignore))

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

def basic_attack(sim,u,target):
    sim.damage(u,target,_yone(u,'AutoAttackDamage'),'physical',label='attack');return True
