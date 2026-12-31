"""Tristana: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_attack, on_tick, modify_incoming_damage, on_death, on_kill
from env.combat.patch19_2 import apply_spell
from env.combat.behavior import ability_ad_multiplier
CHAMPION_ID = 'DA_Tristana19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.638,
 'effect_seconds': 0.638,
 'source_lock_seconds': 0.638,
 'estimate': True,
 'limitations': ['Ifewerthan3targets, lastavailableenemygetsdouble; '
                 'repeat-targetselectionnotexported'],
 'mana_lock_seconds': 0.638,
 'source_cast_seconds': 0.638,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'ADDamage': [135, 135, 205, 310, 310], 'APDamage': [15, 15, 20, 30, 30]}
apply_spell(CHAMPION_ID, SOURCE_VARIABLES, PLAN)
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Throw bombs at 3 nearby enemies and detonate them, each dealing <physicalDamage>@ADDamage@%&nbsp;(%i:scaleAD%) + @APDamage@&nbsp;(%i:scaleAP%)</physicalDamage> physical damage. The final blast deals 200% of @ADDamage@%&nbsp;(%i:scaleAD%) + @APDamage@&nbsp;(%i:scaleAP%) damage instead.'

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

def _ad(u,key):
    return _n(u,key)*ability_ad_multiplier(u)

def on_start(sim,u):
    sim.buff(u,'mana_regen',2)

def on_cast(sim,u,target):
    choices=sim.nearest(u)[:3]
    for i,v in enumerate(choices):sim.damage(u,v,(_ad(u,'ADDamage')+_ap(u,'APDamage'))*(2 if i==len(choices)-1 else 1),'physical')
