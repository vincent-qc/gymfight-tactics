"""Swain: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.engine import distance, neighbors
CHAMPION_ID = 'DA_Swain19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1.361,
 'effect_seconds': 0.618,
 'source_lock_seconds': 1.361,
 'estimate': True,
 'limitations': ['Aura phase begins attransformation,sourcephaseunspecified'],
 'mana_lock_seconds': 1.361,
 'source_cast_seconds': 1.361,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'MaxHealthGainAP': [220, 220, 275, 400, 400],
 'DamagePassiveTransformed': [20, 20, 30, 48, 48],
 'HealAPForSubsequentCasts': [275, 275, 350, 475, 475],
 'DamageIncreaseForSubsequentCasts': [5, 5, 8, 12, 12]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Enter Demon Form, gaining @MaxHealthGainAP@&nbsp;(%i:scaleAP%) max Health and dealing <magicDamage>@DamagePassiveTransformed@&nbsp;(%i:scaleAP%)</magicDamage> magic damage to adjacent enemies every second. Subsequent casts heal @HealAPForSubsequentCasts@&nbsp;(%i:scaleAP%) and increase damage by @DamageIncreaseForSubsequentCasts@&nbsp;(%i:scaleAP%).'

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
    if not u.champion_state.get('swain_demon'):
        u.champion_state['swain_demon']=True;n=_ap(u,'MaxHealthGainAP')
        sim.buff(u,'max_hp',n);sim.heal(u,n,u)
        u.champion_state['swain_bonus_damage']=0
    else:
        sim.heal(u,_ap(u,'HealAPForSubsequentCasts'),u)
        u.champion_state['swain_bonus_damage']+=_ap(u,'DamageIncreaseForSubsequentCasts')

def on_attack(sim,u,target):
    pass

def on_tick(sim,u,dt):
    if u.champion_state.get('swain_demon') and _period(u,'swain_pulse',1,dt):
        for v in _area(sim,u,u.pos,1):sim.damage(u,v,_ap(u,'DamagePassiveTransformed')+u.champion_state.get('swain_bonus_damage',0),'magic',label='passive')

def modify_incoming_damage(sim,u,amount):
    return amount

def on_death(sim,u):
    return False

def on_kill(sim,u,target):
    pass
