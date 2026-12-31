"""Sett: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_start, on_attack, modify_incoming_damage, on_death, on_kill
from env.combat.trait.da_heartsteel19 import upgraded
CHAMPION_ID = 'DA_Sett19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1.2,
 'effect_seconds': 0.282,
 'source_lock_seconds': 1.2,
 'estimate': True,
 'limitations': ['30%futuremaxHPgains require kernelmodifier; initialitems/traits included',
                 'Heartsteelupgraderequires explicitstate or upgraded_championsmetadata'],
 'mana_lock_seconds': 1.2,
 'source_cast_seconds': 1.2,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'HealAmount': [200, 200, 210, 220, 220]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Passive: Gain 30% more max Health from all sources.\n\nActive: Heal @HealAmount@&nbsp;(%i:scaleAP%) + 4%&nbsp;(%i:scaleHealth%) max Health. Strike the target twice, dealing <physicalDamage>7%&nbsp;(%i:scaleHealth%) max Health</physicalDamage> physical damage on each hit.\n\nHeartsteel Upgrade: Every 4 seconds, heal 4% max Health, increased by up to 100% based on missing Health.'

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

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

BONUS_HEALTH_MULTIPLIER = 1.3

def on_cast(sim,u,target):
    sim.heal(u,_ap(u,'HealAmount')+.04*u.stat('max_hp'),u)
    for i in range(2):_after(sim,u,i*_spacing(2),lambda: _hit(sim,u,target,.07*u.stat('max_hp'),'physical'))

def on_tick(sim,u,dt):
    if upgraded(sim, u) and _period(u,'heartsteel_heal',4,dt):
        missing=1-u.hp/max(1,u.stat('max_hp'))
        sim.heal(u,.04*u.stat('max_hp')*(1+missing),u)
