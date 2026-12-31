"""Yasuo: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_start, on_attack, on_tick, modify_incoming_damage, on_death, on_kill
from env.combat.engine import distance, neighbors
from env.combat.behavior import ability_ad_multiplier
CHAMPION_ID = 'DA_Yasuo19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.783,
 'effect_seconds': 0.235,
 'source_lock_seconds': 0.783,
 'estimate': True,
 'limitations': ['Airbornetime0.5s andlinegeometryapproximate'],
 'mana_lock_seconds': 0.783,
 'source_cast_seconds': 0.783,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'AOEHexRadius': [1, 1, 1, 2, 2],
 'SlashDamageAD': [180, 180, 270, 1400, 1400],
 'UltDamageAD': [400, 400, 600, 2500, 2500],
 'UltDamageAOEAD': [180, 180, 270, 2000, 2000],
 'UltDamageAOEAP': [30, 30, 45, 200, 200]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Dash and thrust forward, dealing <physicalDamage>@SlashDamageAD@%&nbsp;(%i:scaleAD%)</physicalDamage> physical damage to enemies in a line.\n\nEvery 3rd cast, knock up the target and deal <physicalDamage>@UltDamageAD@%&nbsp;(%i:scaleAD%)</physicalDamage> physical damage. Then slam them down, dealing <physicalDamage>@UltDamageAOEAD@%&nbsp;(%i:scaleAD%) + @UltDamageAOEAP@&nbsp;(%i:scaleAP%)</physicalDamage> physical damage to enemies within @AOEHexRadius@ Hex.'

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

def _ad(u,key):
    return _n(u,key)*ability_ad_multiplier(u)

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

def on_cast(sim,u,target):
    if u.casts%3:
        for v in _line(sim,u,target):sim.damage(u,v,_ad(u,'SlashDamageAD'),'physical')
    else:
        sim.cc(target,'stun',.5);sim.damage(u,target,_ad(u,'UltDamageAD'),'physical')
        for v in _area(sim,u,target.pos,int(_n(u,'AOEHexRadius'))):sim.damage(u,v,_ad(u,'UltDamageAOEAD')+_ap(u,'UltDamageAOEAP'),'physical')
    _dash(sim,u,target.pos)
