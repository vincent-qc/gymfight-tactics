"""Shyvana: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.patch19_2 import apply_spell
from env.combat.engine import distance, neighbors
CHAMPION_ID = 'DA_Shyvana19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0,
 'effect_seconds': 0,
 'source_lock_seconds': 0,
 'estimate': True,
 'limitations': ['Raw export HP zero, runtime 1000 locked from Set19 public reference; actualunderlyingbaseHPnotverified'],
 'mana_lock_seconds': 0,
 'source_cast_seconds': 0,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'TransformHealthThreshold': [70, 70, 70, 95, 95],
 'DragonHealth': [250, 250, 450, 3000, 3000],
 'DragonAttackSpeed': [150, 150, 150, 250, 250],
 'DamageAP': [100, 100, 150, 3000, 3000],
 'ShieldAP': [350, 350, 400, 1000, 1000]}
apply_spell(CHAMPION_ID, SOURCE_VARIABLES, PLAN)
BASE_STATS_OVERRIDES = {'health': 1000}
SOURCE_DESCRIPTION = 'Passive: At <healing>@TransformHealthThreshold@%</healing> Health, transform into Dragon Form. While transformed, gain @DragonHealth@ max Health, @DragonAttackSpeed@% Attack Speed, and every 3rd attacks deals @DamageAP@&nbsp;(%i:scaleAP%) bonus magic damage in a 1 hex area.\n\nActive: Gain <healing>@ShieldAP@&nbsp;(%i:scaleAP%) + 10%&nbsp;(%i:scaleHealth%) max Health</healing> Shield for <healing>4</healing> seconds.'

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
    sim.shield(u,_ap(u,'ShieldAP')+.1*u.stat('max_hp'),4)

def on_attack(sim,u,target):
    if u.champion_state.get('transformed') and u.attacks%3==0:
        for v in _area(sim,u,target.pos,1):sim.damage(u,v,_ap(u,'DamageAP'),'magic',label='passive')

def on_tick(sim,u,dt):
    if not u.champion_state.get('transformed') and u.hp/u.stat('max_hp')<=_n(u,'TransformHealthThreshold')/100:
        u.champion_state['transformed']=True
        n=_n(u,'DragonHealth');sim.buff(u,'max_hp',n);sim.heal(u,n,u)
        sim.buff(u,'as',_base_as(u)*_n(u,'DragonAttackSpeed')/100)

def modify_incoming_damage(sim,u,amount):
    return amount

def on_death(sim,u):
    return False

def on_kill(sim,u,target):
    pass
