"""Vi: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.patch19_2 import apply_spell
from env.combat.engine import distance, neighbors
from env.combat.behavior import ability_ad_multiplier
CHAMPION_ID = 'DA_Vi19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.646,
 'effect_seconds': 0.305,
 'source_lock_seconds': 2,
 'estimate': True,
 'limitations': ['EDMupgraderequires explicitstate; slamcadenceinterpolatedexportedwindow'],
 'mana_lock_seconds': 2,
 'source_cast_seconds': 0.646,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'NumBonusAlliesForShield': [2, 2, 2, 10, 10],
 'BoardSlamsTotal': [5, 5, 5, 40, 40],
 'ShieldAmountAP': [300, 300, 400, 2500, 2500],
 'AllyShieldPercentAP': [125, 125, 165, 215, 215],
 'ADDamageOnTarget': [130, 130, 200, 1500, 1500],
 'ADDamageOnOtherUnits': [35, 35, 55, 500, 500]}
apply_spell(CHAMPION_ID, SOURCE_VARIABLES, PLAN)
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Summon 2 giant hologram fists. Gain <healing>@ShieldAmountAP@&nbsp;(%i:scaleAP%)</healing> Shield for <healing>2</healing> seconds and grant <healing>@AllyShieldPercentAP@&nbsp;(%i:scaleAP%)</healing> Shield to @NumBonusAlliesForShield@ nearby allies. Slam the target @BoardSlamsTotal@ times, each dealing <physicalDamage>@ADDamageOnTarget@%&nbsp;(%i:scaleAD%)</physicalDamage> physical damage to them and @ADDamageOnOtherUnits@%&nbsp;(%i:scaleAD%) damage to all other enemies within 2 hexes.\n\nEDM Upgrade: Slam one more time and heal 15% of damage dealt by this ability.'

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
    sim.shield(u,_ap(u,'ShieldAmountAP'),2)
    for v in sorted([v for v in sim.allies(u) if v is not u],key=lambda v:distance(u.pos,v.pos))[:int(_n(u,'NumBonusAlliesForShield'))]:sim.shield(v,_ap(u,'AllyShieldPercentAP'),2)
    upgraded=_upgrade(sim,u,'edm');count=int(_n(u,'BoardSlamsTotal'))+int(upgraded)
    for i in range(count):
        def slam():
            lost=0
            if target.alive:lost+=sim.damage(u,target,_ad(u,'ADDamageOnTarget'),'physical')
            for v in _area(sim,u,target.pos,2):
                if v is not target:lost+=sim.damage(u,v,_ad(u,'ADDamageOnOtherUnits'),'physical')
            if upgraded:sim.heal(u,.15*lost,u)
        _after(sim,u,i*_spacing(count),slam)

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
