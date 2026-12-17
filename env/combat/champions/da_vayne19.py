"""Vayne: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.engine import distance, neighbors
from env.combat.behavior import ability_ad_multiplier
CHAMPION_ID = 'DA_Vayne19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.697,
 'effect_seconds': 0.073,
 'source_lock_seconds': 0.697,
 'estimate': True,
 'limitations': ['Tumble radius and landing priorities estimated from batch005.'],
 'mana_lock_seconds': 0.697,
 'source_cast_seconds': 0.697,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'PercentMaxHealthDamage': [1.5, 1.5, 2.5, 20, 20], 'DamageAD': [175, 175, 265, 2400, 2400]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = "Passive: On cast or when hit, tumble and gain 40%&nbsp;(%i:scaleAP%) Durability for 2 seconds. (4 second cooldown)\n\nActive: Gain demonic power, enhancing the next 3 attacks to deal <physicalDamage>@DamageAD@%&nbsp;(%i:scaleAD%)</physicalDamage> physical damage + @PercentMaxHealthDamage@% of the target's max Health as true damage."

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
    # Estimated from batch005 back-row displacements. The damage source
    # can be distant, so keep an existing attack target when possible.
    enemies=sim.enemies(u)
    if not enemies:return
    focus=next((v.pos for v in enemies if v.uid==u.target),center)
    occupied={v.pos for v in sim.units if v.alive}
    cells=[(r,c) for r in range(8) for c in range(7)]
    choices=[p for p in cells if p not in occupied and 0<distance(u.pos,p)<=3]
    if not choices:return
    def score(p):
        reach=max(0,distance(p,focus)-u.stat('range'))
        safety=min(distance(p,v.pos) for v in enemies)
        depth=p[0] if u.team==0 else 7-p[0]
        return reach,-safety,depth,-distance(u.pos,p)
    old=u.pos
    u.pos=min(choices,key=score)
    sim.emit('move',u,position=list(u.pos),previous=list(old))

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

def _vayne_tumble(sim,u,target):
    if sim.t<u.champion_state.get('vayne_tumble_ready',0):return
    u.champion_state['vayne_tumble_ready']=sim.t+4
    sim.buff(u,'durability',.4*u.stat('ap')/100,2);_dash(sim,u,target.pos)

def on_start(sim,u):
    pass

def on_cast(sim,u,target):
    u.champion_state['vayne_shots']=3;_vayne_tumble(sim,u,target)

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
    if u.champion_state.get('vayne_shots',0)<=0:return False
    u.champion_state['vayne_shots']-=1
    sim.damage(u,target,_ad(u,'DamageAD'),'physical',label='attack')
    sim.damage(u,target,_n(u,'PercentMaxHealthDamage')/100*target.stat('max_hp'),'true',label='passive')
    return True

def on_damaged(sim,u,source,amount,label):
    if amount>0 and u.hp>0:_vayne_tumble(sim,u,source)
