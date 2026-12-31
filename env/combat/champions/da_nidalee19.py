"""Nidalee: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.patch19_2 import apply_spell
from env.combat.engine import distance, neighbors
CHAMPION_ID = 'DA_Nidalee19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1.483,
 'effect_seconds': 0.757,
 'source_lock_seconds': 1.483,
 'estimate': True,
 'limitations': ['Default human form; cougar requires explicit state.form',
                 'Flower positions/delay0.5s unspecified; same target-area approximation',
                 'Form changes delegated suppliedstate; unknownformupgrade disabled'],
 'mana_lock_seconds': 1.483,
 'source_cast_seconds': 1.483,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'NumPounces': [4, 4, 4, 99, 99],
 'ExtraDamagePercentPerPounce': [40, 40, 40, 75, 75],
 'PounceDamageAP': [150, 150, 225, 2000, 2000],
 'HealAP': [350, 350, 525, 2000, 2000],
 'SpearDamageAP': [360, 360, 540, 3000, 3000],
 'FlowerDamageAP': [80, 80, 120, 500, 500]}
apply_spell(CHAMPION_ID, SOURCE_VARIABLES, PLAN)
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Pounce Party: Pounce @NumPounces@ times on enemies, dealing <magicDamage>@PounceDamageAP@&nbsp;(%i:scaleAP%)</magicDamage> magic damage, increased by @ExtraDamagePercentPerPounce@% each pounce.\n\nDance of Life: Heal @HealAP@&nbsp;(%i:scaleAP%). Hurl a javelin at the target, dealing <magicDamage>@SpearDamageAP@&nbsp;(%i:scaleAP%)</magicDamage> magic damage and scattering 3 flowers around them. Flowers deal <magicDamage>@FlowerDamageAP@&nbsp;(%i:scaleAP%)</magicDamage> magic damage to enemies in a 1 Hex radius after a brief delay.\n\nCasts Pounce Party in Cougar Form and Dance of Life in Human form.'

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
    if u.champion_state.get('form','human')=='cougar':
        count=int(_n(u,'NumPounces'))
        for i in range(count):
            def pounce(i=i):
                choices=sim.nearest(u)
                if not choices:return
                v=choices[0];_dash(sim,u,v.pos)
                sim.damage(u,v,_ap(u,'PounceDamageAP')*(1+_n(u,'ExtraDamagePercentPerPounce')/100*i),'magic')
            _after(sim,u,i*_spacing(count),pounce)
    else:
        sim.heal(u,_ap(u,'HealAP'),u)
        sim.damage(u,target,_ap(u,'SpearDamageAP'),'magic')
        for i in range(3):
            _after(sim,u,.5,lambda: [_hit(sim,u,v,_ap(u,'FlowerDamageAP'),'magic') for v in _area(sim,u,target.pos,1)])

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
