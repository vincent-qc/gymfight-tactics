"""Rakan: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.engine import distance, neighbors
CHAMPION_ID = 'DA_Rakan19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1.135,
 'effect_seconds': 0.421,
 'source_lock_seconds': 1.135,
 'estimate': True,
 'limitations': ['Dashgroupselection andbriefknockup0.25sapproximate',
                 'Clone creation not specified by abilitytext; removed unconditional fabricated '
                 'clones'],
 'mana_lock_seconds': 1.135,
 'source_cast_seconds': 1.135,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'NumFeathers': [8, 8, 8, 32, 32], 'APDamage': [125, 125, 210, 2400, 2400]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Dash to a nearby group of enemies, then fling @NumFeathers@ feathers split amongst enemies within 1 hex, each dealing <magicDamage>@APDamage@&nbsp;(%i:scaleAP%)</magicDamage> magic damage.\n\nThe main Rakan hits enemies within 2 hexes and briefly knocks up them up.'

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
    _dash(sim,u,target.pos)
    radius=2 if not u.champion_state.get('rakan_clone') else 1
    choices=_area(sim,u,u.pos,radius)
    for i in range(int(_n(u,'NumFeathers'))):
        if choices:_hit(sim,u,choices[i%len(choices)],_ap(u,'APDamage'),'magic')
    if radius==2:
        for v in choices:sim.cc(v,'stun',.25)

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
