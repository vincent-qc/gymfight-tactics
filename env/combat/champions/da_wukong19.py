"""Wukong: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_start, on_attack, on_tick, modify_incoming_damage, on_death, on_kill
from env.combat.engine import distance
from env.combat.behavior import ability_ad_multiplier
CHAMPION_ID = 'DA_Wukong19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.118,
 'effect_seconds': 0.045,
 'source_lock_seconds': 0.118,
 'estimate': True,
 'limitations': ['Sixcloneoutward/returnpaths collapsedonehitperenemyinradius2; '
                 'exactmultiplecrossingsunknown'],
 'mana_lock_seconds': 0.118,
 'source_cast_seconds': 0.118,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'HealAP': [400, 400, 500, 2000, 2000], 'DamageAD': [30, 30, 45, 2500, 2500]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Heal @HealAP@&nbsp;(%i:scaleAP%) + 8%&nbsp;(%i:scaleHealth%) max Health and send out 6 clones in a 2 Hex circle that quickly return. Clones steal 5 Armor and Magic Resist from enemies they pass through and deal <physicalDamage>@DamageAD@%&nbsp;(%i:scaleAD%)</physicalDamage> physical damage. When they return, Wukong gains the stolen defenses.'

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

def _ad(u,key):
    return _n(u,key)*ability_ad_multiplier(u)

def _area(sim,u,center,radius):
    return [v for v in sim.enemies(u) if distance(v.pos,center)<=radius]

def on_cast(sim,u,target):
    sim.heal(u,_ap(u,'HealAP')+.08*u.stat('max_hp'),u)
    choices=_area(sim,u,u.pos,2)
    for v in choices:
        sim.damage(u,v,_ad(u,'DamageAD'),'physical');sim.buff(v,'armor',-5);sim.buff(v,'mr',-5)
        sim.buff(u,'armor',5);sim.buff(u,'mr',5)
