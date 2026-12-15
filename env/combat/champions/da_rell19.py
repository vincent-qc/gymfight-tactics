"""Rell: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.engine import distance, neighbors
CHAMPION_ID = 'DA_Rell19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 2.439,
 'effect_seconds': 0.934,
 'source_lock_seconds': 4,
 'estimate': True,
 'limitations': ['Three speaker geometry overlaps unresolved; onecombined radius2wave persecond',
                 'Mounted form requires explicitstate.form; no guessed form transition'],
 'mana_lock_seconds': 4,
 'source_cast_seconds': 2.439,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'SlamSingleTargetDamageMultOfConeDamage': [120, 120, 120, 2000, 2000],
 'SlamDamageMultOfConeDamage': [180, 180, 180, 2000, 2000],
 'ShieldAmount': [650, 650, 800, 2000, 2000],
 'PercentArmorMRSpeakerDamage': [80, 80, 120, 1500, 1500]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Rhythm Blaster: For 4 seconds, gain <healing>@ShieldAmount@&nbsp;(%i:scaleAP%)</healing> Shield and summon 3 speakers. Each second, they blast a wave of sound, dealing <magicDamage>@PercentArmorMRSpeakerDamage@%&nbsp;(%i:scaleArmor%) + @PercentArmorMRSpeakerDamage@%&nbsp;(%i:scaleMR%)</magicDamage> magic damage to enemies hit.\n\nMetal Pony Club: Slam into a crowd of enemies, dealing @SlamSingleTargetDamageMultOfConeDamage@% of <magicDamage>@PercentArmorMRSpeakerDamage@%&nbsp;(%i:scaleArmor%) + @PercentArmorMRSpeakerDamage@%&nbsp;(%i:scaleMR%)</magicDamage> magic damage to the center enemy and @SlamDamageMultOfConeDamage@% of @PercentArmorMRSpeakerDamage@%&nbsp;(%i:scaleArmor%) + @PercentArmorMRSpeakerDamage@%&nbsp;(%i:scaleMR%) damage split among enemies within 2 hexes.\n\nCasts Rhythm Blaster while unmounted and Metal Pony Club while mounted.'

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
    n=_n(u,'PercentArmorMRSpeakerDamage')/100*(u.stat('armor')+u.stat('mr'))
    if u.champion_state.get('form','unmounted')=='mounted':
        sim.damage(u,target,n*_n(u,'SlamSingleTargetDamageMultOfConeDamage')/100,'magic')
        others=_area(sim,u,target.pos,2)
        for v in others:sim.damage(u,v,n*_n(u,'SlamDamageMultOfConeDamage')/100/max(1,len(others)),'magic')
    else:
        sim.shield(u,_ap(u,'ShieldAmount'),4)
        for i in range(4):
            _after(sim,u,i+1,lambda: [_hit(sim,u,v,n,'magic') for v in _area(sim,u,u.pos,2)])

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
