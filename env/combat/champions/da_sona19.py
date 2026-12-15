"""Sona: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.engine import distance, neighbors
CHAMPION_ID = 'DA_Sona19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 2.598,
 'effect_seconds': 1.266,
 'source_lock_seconds': 2.598,
 'estimate': True,
 'limitations': ['Raw export HP zero, runtime 1000 locked from Set19 public reference',
                 'Nearbyallyshieldselectionusesmostdamagedtieorderbecauseprioritynotexported'],
 'mana_lock_seconds': 2.598,
 'source_cast_seconds': 2.598,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'PassiveNumEnemies': [3, 3, 3, 10, 10],
 'PassiveNumAllies': [2, 2, 2, 5, 5],
 'PassiveDuration': [3, 3, 3, 10, 10],
 'ActiveStunDuration': [2, 2, 2, 30, 30],
 'ActiveShieldDuration': [5, 5, 5, 10, 10],
 'ManaPerPassiveTick': [30, 30, 30, 100, 100],
 'PassiveDamage': [120, 120, 180, 1000, 1000],
 'PassiveShield': [40, 40, 65, 9999, 9999],
 'ActiveDamage': [1750, 1750, 2750, 9999999, 9999999],
 'ActiveShieldBase': [300, 300, 650, 99999, 99999]}
BASE_STATS_OVERRIDES = {'health': 1000}
SOURCE_DESCRIPTION = 'Passive: Cannot attack, instead every 3 seconds, gain @ManaPerPassiveTick@ Mana, deal <magicDamage>@PassiveDamage@&nbsp;(%i:scaleAP%)</magicDamage> magic damage to the @PassiveNumEnemies@ nearest enemies, and @PassiveNumAllies@ allies gain <healing>@PassiveShield@&nbsp;(%i:scaleAP%)</healing> Shield for <healing>@PassiveDuration@</healing> seconds. Sona is Unstoppable.\n\nActive: Unleash a sonic wave across the battlefield, dealing <magicDamage>@ActiveDamage@&nbsp;(%i:scaleAP%)</magicDamage> magic damage split between all enemies and Stunning them for @ActiveStunDuration@ seconds. Allies gain <healing>@ActiveShieldBase@&nbsp;(%i:scaleAP%)</healing> Shield split amongst allies for @ActiveShieldDuration@ seconds.'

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
    sim.cc(u,'immune',999999);u.status['disarm']=999999

def on_cast(sim,u,target):
    enemies=sim.enemies(u);allies=sim.allies(u)
    for v in enemies:
        sim.damage(u,v,_ap(u,'ActiveDamage')/max(1,len(enemies)),'magic');sim.cc(v,'stun',_n(u,'ActiveStunDuration'))
    for v in allies:sim.shield(v,_ap(u,'ActiveShieldBase')/max(1,len(allies)),_n(u,'ActiveShieldDuration'))

def on_attack(sim,u,target):
    pass

def on_tick(sim,u,dt):
    if _period(u,'sona_passive',3,dt):
        _mana(sim,u,_n(u,'ManaPerPassiveTick'),'sona_passive')
        for v in sim.nearest(u)[:int(_n(u,'PassiveNumEnemies'))]:sim.damage(u,v,_ap(u,'PassiveDamage'),'magic',label='passive')
        allies=sorted(sim.allies(u),key=lambda v:v.hp/max(1,v.stat('max_hp')))
        for v in allies[:int(_n(u,'PassiveNumAllies'))]:sim.shield(v,_ap(u,'PassiveShield'),_n(u,'PassiveDuration'))

def modify_incoming_damage(sim,u,amount):
    return amount

def on_death(sim,u):
    return False

def on_kill(sim,u,target):
    pass

INTRINSIC_STATUSES = ('disarm',)
