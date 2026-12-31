"""Smeech: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.patch19_2 import apply_spell
from env.combat.engine import distance, neighbors
from env.combat.behavior import ability_ad_multiplier
CHAMPION_ID = 'DA_Smeech19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': True,
 'cast_seconds': 1.088,
 'effect_seconds': 0.229,
 'source_lock_seconds': 1.088,
 'estimate': True,
 'limitations': ['Randombeatdistributionuniformnotexported',
                 'Generatedemblems andescalatingthresholdnotcombatimplemented',
                 'Fourstrikecadence interpolated'],
 'mana_lock_seconds': 1.088,
 'source_cast_seconds': 1.088,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'BeatGainMin': [1, 1, 1, 4, 4],
 'BeatGainMax': [4, 4, 4, 10, 10],
 'ShieldDuration': [3, 3, 3, 10, 10],
 'ShieldAP': [200, 200, 300, 40000, 40000],
 'AoEDamageAD': [225, 225, 350, 6600, 6600],
 'BaseDamagePerStrike': [200, 200, 300, 2600, 2600],
 'DamagePerBeat': [10, 10, 15, 350, 350]}
apply_spell(CHAMPION_ID, SOURCE_VARIABLES, PLAN)
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = "Passive: Gain between @BeatGainMin@ and @BeatGainMax@ Beats per attack. Every 4 seconds, cast.\n\nActive: Gain <healing>@ShieldAP@&nbsp;(%i:scaleAP%)</healing> Shield for <healing>@ShieldDuration@</healing> seconds and deal <physicalDamage>@AoEDamageAD@%&nbsp;(%i:scaleAD%)</physicalDamage> physical damage to all enemies within 2 hexes. Then strike the current target 4 times, each dealing <physicalDamage>@BaseDamagePerStrike@%&nbsp;(%i:scaleAD%)</physicalDamage> physical damage + @DamagePerBeat@%&nbsp;(%i:scaleAD%) per Beat.\n\nAfter unleashing 15 Beats, gain an emblem of a trait you don't have active and increase the number of Beats required."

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
    sim.buff(u,'mana_regen',1)

def on_cast(sim,u,target):
    beats=u.champion_state.pop('beats',0);sim.shield(u,_ap(u,'ShieldAP'),_n(u,'ShieldDuration'))
    for v in _area(sim,u,u.pos,2):sim.damage(u,v,_ad(u,'AoEDamageAD'),'physical')
    for i in range(4):_after(sim,u,i*_spacing(4),lambda: _hit(sim,u,target,_ad(u,'BaseDamagePerStrike')+_ad(u,'DamagePerBeat')*beats,'physical'))
    u.champion_state['unleashed_beats']=u.champion_state.get('unleashed_beats',0)+beats

def on_attack(sim,u,target):
    u.champion_state['beats']=u.champion_state.get('beats',0)+sim.rng.randint(int(_n(u,'BeatGainMin')),int(_n(u,'BeatGainMax')))

def on_tick(sim,u,dt):
    u.champion_state['smeech_cast']=u.champion_state.get('smeech_cast',0)+dt
    if u.champion_state['smeech_cast']+1e-8>=4 and u.status.get('stun',0)<=sim.t:
        u.champion_state['smeech_cast']-=4
        choices=sim.nearest(u)
        if choices:
            u.casts+=1;u.next_action=max(u.next_action,sim.t+PLAN['cast_seconds'])
            sim.emit('cast',u,choices[0],ability=u.definition['ability']['name']);sim.invoke(u,'on_cast',choices[0])

def modify_incoming_damage(sim,u,amount):
    return amount

def on_death(sim,u):
    return False

def on_kill(sim,u,target):
    pass
