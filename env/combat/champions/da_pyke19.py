"""Pyke: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.patch19_2 import apply_spell
from env.combat.engine import distance, neighbors
from env.combat.behavior import ability_ad_multiplier
from env.combat.projectiles import dash_to_target
from env.lib.hex import cube
CHAMPION_ID = 'DA_Pyke19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1.001,
 'effect_seconds': 0.483,
 'source_lock_seconds': 1.001,
 'estimate': True,
 'limitations': ['Xshape approximated radius1',
                 'Exactdashoutandreturn path omitted; passive scans perkernel tick rather than '
                 'continuous event'],
 'mana_lock_seconds': 1.001,
 'source_cast_seconds': 1.001,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'ExecuteAP': [2, 2, 2, 85, 85],
 'BigBoomADDamage': [300, 300, 470, 4000, 4000],
 'DashADDamage': [90, 90, 135, 800, 800]}
apply_spell(CHAMPION_ID, SOURCE_VARIABLES, PLAN)
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Passive: Whenever an enemy drops below 8% + @ExecuteAP@%&nbsp;(%i:scaleAP%) max Health, instantly cast on them, then dash back to the current target.\n\nActive: Deal <physicalDamage>@BigBoomADDamage@%&nbsp;(%i:scaleAD%)</physicalDamage> physical damage to the target and @DashADDamage@%&nbsp;(%i:scaleAD%) to all other enemies in an X shape. Execute any enemies below <healing>8% + @ExecuteAP@%&nbsp;(%i:scaleAP%)</healing> Health.'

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
    threshold=.08+_ap(u,'ExecuteAP')/100
    sim.damage(u,target,_ad(u,'BigBoomADDamage'),'physical')
    # The two diagonal axes of the hex grid form the X through the target.
    x, y, _ = cube(target.pos)
    for v in sim.nearest(u):
        vx, vy, _ = cube(v.pos)
        if v is not target and (vx == x or vy == y):
            sim.damage(u, v, _ad(u, 'DashADDamage'), 'physical')
    for v in sim.enemies(u):
        if v.hp/v.stat('max_hp')<threshold:_execute(sim,u,v)

def on_attack(sim,u,target):
    pass

def on_tick(sim,u,dt):
    threshold=.08+_ap(u,'ExecuteAP')/100
    choices=[v for v in sim.enemies(u) if v.hp/v.stat('max_hp')<threshold]
    if choices and not u.champion_state.get('execute_busy'):
        u.champion_state['execute_busy']=True;u.casts+=1
        current = next((v for v in sim.nearest(u) if v.uid == u.target), None)
        dash_to_target(sim, u, choices[0], 'pyke_execute')
        sim.invoke(u, 'on_cast', choices[0])
        if current and current.alive:
            dash_to_target(sim, u, current, 'pyke_return')
        u.champion_state['execute_busy'] = False

def modify_incoming_damage(sim,u,amount):
    return amount

def on_death(sim,u):
    return False

def on_kill(sim,u,target):
    pass
