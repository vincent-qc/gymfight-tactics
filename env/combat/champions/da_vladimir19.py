"""Vladimir: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.patch19_2 import apply_spell
from env.combat.engine import distance, neighbors
CHAMPION_ID = 'DA_Vladimir19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.961,
 'effect_seconds': 0.143,
 'source_lock_seconds': 0.961,
 'estimate': True,
 'limitations': ['Chandelierepicenter choosescurrenttarget; exactselectionnotexported'],
 'mana_lock_seconds': 0.961,
 'source_cast_seconds': 0.961,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'PassiveOmnivamp': [30, 30, 30, 100, 100],
 'NumCastsForChandelier': [5, 5, 5, 1, 1],
 'APDamage': [110, 110, 165, 999, 999],
 'ChandelierDamage': [400, 400, 640, 9999, 9999]}
apply_spell(CHAMPION_ID, SOURCE_VARIABLES, PLAN)
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Passive: Gain @PassiveOmnivamp@% Omnivamp. Debuffed enemies are Captivated.\n\nActive: Deal <magicDamage>@APDamage@&nbsp;(%i:scaleAP%)</magicDamage> magic damage to the 3 nearest enemies and Captivate them for 3 seconds.\n\nEvery @NumCastsForChandelier@th cast, drop a chandelier on the board. It deals <magicDamage>@ChandelierDamage@&nbsp;(%i:scaleAP%)</magicDamage> magic damage to all enemies, reduced by 10% per hex they are away from the epicenter.\n\nDebuffs: Burn, Wound, Shred, Sunder, Mana Reave, Weaken, Slow, Vunerable'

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
    sim.buff(u,'vamp',_n(u,'PassiveOmnivamp')/100)

def on_cast(sim,u,target):
    for v in sim.nearest(u)[:3]:sim.damage(u,v,_ap(u,'APDamage'),'magic');sim.cc(v,'captivated',3)
    if u.casts%int(_n(u,'NumCastsForChandelier'))==0:
        for v in sim.enemies(u):sim.damage(u,v,_ap(u,'ChandelierDamage')*max(0,1-.1*distance(v.pos,target.pos)),'magic')

def on_attack(sim,u,target):
    pass

def on_tick(sim,u,dt):
    for v in sim.enemies(u):
        if any(v.status.get(k,0)>sim.t for k in ('burn','wound','shred','sunder','mana_reave','weaken','weaken_amp','slow','vulnerable')):sim.cc(v,'captivated',dt)

def modify_incoming_damage(sim,u,amount):
    return amount

def on_death(sim,u):
    return False

def on_kill(sim,u,target):
    pass
