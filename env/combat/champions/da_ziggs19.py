"""Ziggs: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_start, on_tick, modify_incoming_damage, on_death, on_kill
from env.combat.patch19_2 import apply_spell
from env.combat.engine import distance
CHAMPION_ID = 'DA_Ziggs19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.8,
 'effect_seconds': 0.8,
 'source_lock_seconds': 0.8,
 'estimate': True,
 'limitations': ['Projectiletravelnotseparatedfromcastdelay; noexportedhitSeconds'],
 'mana_lock_seconds': 0.8,
 'source_cast_seconds': 0.8,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'AADamageAP': [37, 37, 56, 84, 84],
 'InitialDamage': [155, 155, 235, 355, 355],
 'SecondaryDamageAP': [70, 70, 105, 160, 160]}
apply_spell(CHAMPION_ID, SOURCE_VARIABLES, PLAN)
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Passive: Attacks deal @AADamageAP@&nbsp;(%i:scaleAP%) bonus magic damage.\n\nActive: Throw a bomb at the target that deals <magicDamage>@InitialDamage@&nbsp;(%i:scaleAP%)</magicDamage> magic damage to them and <magicDamage>@SecondaryDamageAP@&nbsp;(%i:scaleAP%)</magicDamage> magic damage to adjacent enemies.'

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

def _area(sim,u,center,radius):
    return [v for v in sim.enemies(u) if distance(v.pos,center)<=radius]

def on_cast(sim,u,target):
    sim.damage(u,target,_ap(u,'InitialDamage'),'magic')
    for v in _area(sim,u,target.pos,1):
        if v is not target:sim.damage(u,v,_ap(u,'SecondaryDamageAP'),'magic')

def on_attack(sim,u,target):
    sim.damage(u,target,_ap(u,'AADamageAP'),'magic',label='passive')
