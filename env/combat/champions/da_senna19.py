"""Senna: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.engine import distance, neighbors
from env.combat.behavior import ability_ad_multiplier
CHAMPION_ID = 'DA_Senna19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1.199,
 'effect_seconds': 1.199,
 'source_lock_seconds': 1.199,
 'estimate': True,
 'limitations': ['Marks arecaster-owned; cross-Senna markownershipsourceunspecified'],
 'mana_lock_seconds': 1.199,
 'source_cast_seconds': 1.199,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'SpellAD': [175, 175, 265, 450, 450], 'SpellAP': [25, 25, 35, 60, 60]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Blast the target, dealing <physicalDamage>@SpellAD@%&nbsp;(%i:scaleAD%) + @SpellAP@&nbsp;(%i:scaleAP%)</physicalDamage> physical damage and marking them. If they are marked, detonate it instead, dealing 150% of @SpellAD@%&nbsp;(%i:scaleAD%) + @SpellAP@&nbsp;(%i:scaleAP%) damage.\n\nOn detonation or killing a marked enemy, gain 8% Damage Amp until the end of combat.'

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
    key='senna_mark:'+target.uid
    marked=u.champion_state.get(key,False)
    sim.damage(u,target,(_ad(u,'SpellAD')+_ap(u,'SpellAP'))*(1.5 if marked else 1),'physical')
    if marked:
        u.champion_state.pop(key,None);sim.buff(u,'amp',.08)
    else:
        u.champion_state[key]=True
        if not target.alive:u.champion_state.pop(key,None);sim.buff(u,'amp',.08)

def on_attack(sim,u,target):
    pass

def on_tick(sim,u,dt):
    for v in sim.units:
        key='senna_mark:'+v.uid
        if not v.alive and u.champion_state.pop(key,False):sim.buff(u,'amp',.08)

def modify_incoming_damage(sim,u,amount):
    return amount

def on_death(sim,u):
    return False

def on_kill(sim,u,target):
    pass
