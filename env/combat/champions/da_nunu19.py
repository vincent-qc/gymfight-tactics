"""Nunu & Willump: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.engine import distance, neighbors
CHAMPION_ID = 'DA_Nunu19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.333,
 'effect_seconds': 0.5,
 'source_lock_seconds': 0.333,
 'estimate': True,
 'limitations': ['Rolling path/contact timing approximated by1speriodic radius anddash',
                 'Damagegrowth chooses multiplicative30%percast; exact source stacking unspecified',
                 'Size-to-hex radiusquantization approximatescontinuouscollision'],
 'mana_lock_seconds': 0.333,
 'source_cast_seconds': 0.333,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'ManaRegen': [10, 10, 10, 40, 40],
 'SizeDamageIncrease': [30, 30, 30, 200, 200],
 'Damage': [120, 120, 180, 1500, 1500]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Passive: Gain @ManaRegen@ Mana Regen. Slowly roll around a disco ball, dealing <magicDamage>@Damage@&nbsp;(%i:scaleAP%)</magicDamage> magic damage to all enemies it passes through.\n\nActive: For the rest of combat, move faster and increase the size and damage of the disco ball by @SizeDamageIncrease@%.'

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
    sim.buff(u,'mana_regen',_n(u,'ManaRegen'))
    u.status['disarm']=999999

def on_cast(sim,u,target):
    u.champion_state['disco_growth']=u.champion_state.get('disco_growth',0)+1

def on_attack(sim,u,target):
    pass

def on_tick(sim,u,dt):
    if _period(u,'roll_tick',1,dt):
        growth=u.champion_state.get('disco_growth',0)
        for v in _area(sim,u,u.pos,1+int(growth*_n(u,'SizeDamageIncrease')/100)):
            sim.damage(u,v,_ap(u,'Damage')*(1+_n(u,'SizeDamageIncrease')/100)**growth,'magic',label='passive')
        choices=sim.nearest(u)
        if choices:_dash(sim,u,choices[0].pos)

def modify_incoming_damage(sim,u,amount):
    return amount

def on_death(sim,u):
    return False

def on_kill(sim,u,target):
    pass

INTRINSIC_STATUSES = ('disarm',)
