"""Renekton: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_start, on_attack, on_tick, modify_incoming_damage, on_death, on_kill
from env.combat.engine import distance
from env.combat.behavior import ability_ad_multiplier
CHAMPION_ID = 'DA_Renekton19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1.212,
 'effect_seconds': 0.453,
 'source_lock_seconds': 1.212,
 'estimate': True,
 'limitations': ['CatalogpreviewdamageusesdisplayHP; sourceequationtakesprecedence'],
 'mana_lock_seconds': 1.212,
 'source_cast_seconds': 1.212,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'MaxHealthAP': [180, 180, 230, 325, 325], 'DamageAD': [100, 100, 145, 240, 240]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Grow larger, gaining @MaxHealthAP@&nbsp;(%i:scaleAP%) max Health for the rest of combat. Then spin, dealing <physicalDamage>8%&nbsp;(%i:scaleHealth%) max Health + @DamageAD@%&nbsp;(%i:scaleAD%)</physicalDamage> physical damage to adjacent enemies.'

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

def _ad(u,key):
    return _n(u,key)*ability_ad_multiplier(u)

def _area(sim,u,center,radius):
    return [v for v in sim.enemies(u) if distance(v.pos,center)<=radius]

def on_cast(sim,u,target):
    n=_ap(u,'MaxHealthAP');sim.buff(u,'max_hp',n);sim.heal(u,n,u)
    for v in _area(sim,u,u.pos,1):sim.damage(u,v,.08*u.stat('max_hp')+_ad(u,'DamageAD'),'physical')
