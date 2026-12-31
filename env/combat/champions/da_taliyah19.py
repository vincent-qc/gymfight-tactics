"""Taliyah: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.trait.da_encore19 import projectile_damage
from env.combat.engine import distance, neighbors
CHAMPION_ID = 'DA_Taliyah19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1.911,
 'effect_seconds': 1.911,
 'source_lock_seconds': 1.911,
 'estimate': True,
 'limitations': ['Surflinewidth/reposition andbrief0.25sknockupgeometryapproximate'],
 'mana_lock_seconds': 1.911,
 'source_cast_seconds': 1.911,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'WaveEveryNthCast': [3, 3, 3, 1, 1],
 'SmallSpellDamageAP': [200, 200, 300, 2000, 2000],
 'SpellDamageAP': [160, 160, 240, 2000, 2000],
 'PercentMaxHPDamageAP': [3, 3, 4, 50, 50]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Throw 3 rocks at the target, each dealing <magicDamage>@SmallSpellDamageAP@&nbsp;(%i:scaleAP%)</magicDamage> magic damage.\n\nEvery @WaveEveryNthCast@rd cast, quickly reposition and surf in a line instead. Enemies hit take <magicDamage>@SpellDamageAP@&nbsp;(%i:scaleAP%) + @PercentMaxHPDamageAP@%&nbsp;(%i:scaleAP%) max Health</magicDamage> magic damage and are briefly knocked up.'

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
    sim.buff(u,'mana_regen',2)

def on_cast(sim,u,target):
    if u.casts%int(_n(u,'WaveEveryNthCast')):
        for i in range(3):_after(sim,u,i*_spacing(3),lambda:projectile_damage(sim,u,target,_ap(u,'SmallSpellDamageAP'),'magic'))
    else:
        for v in _line(sim,u,target):
            sim.damage(u,v,_ap(u,'SpellDamageAP')+_ap(u,'PercentMaxHPDamageAP')/100*v.stat('max_hp'),'magic');sim.cc(v,'stun',.25)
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
