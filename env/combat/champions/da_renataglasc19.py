"""Renata Glasc: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_attack, on_tick, modify_incoming_damage, on_death, on_kill
from env.combat.patch19_2 import apply_spell
CHAMPION_ID = 'DA_RenataGlasc19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.933,
 'effect_seconds': 0.197,
 'source_lock_seconds': 0.933,
 'estimate': True,
 'limitations': ['Toxin unpoisonedprioritymarker persists afterexpiration; stacking refresh rules '
                 'not exported'],
 'mana_lock_seconds': 0.933,
 'source_cast_seconds': 0.933,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'ToxinDamageAP': [160, 160, 240, 580, 580]}
apply_spell(CHAMPION_ID, SOURCE_VARIABLES, PLAN)
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = "Fire a musical bar at the target, applying 2 stacks of Toxin. Toxin stacks deal <magicDamage>@ToxinDamageAP@&nbsp;(%i:scaleAP%)</magicDamage> magic damage over 15 seconds. Additionally, apply 1 stack of Toxin to 2 nearby enemies, prioritizing unpoisoned enemies.\n\nEnemies are Captivated for 3 seconds upon Toxin application, increased to 6 seconds if their star level is less than Renata's.\n\nCaptivated enemies grant bonuses to Classical champions."

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

def on_start(sim,u):
    sim.buff(u,'mana_regen',2)

def on_cast(sim,u,target):
    choices=[v for v in sim.nearest(u) if v is not target]
    choices.sort(key=lambda v:bool(u.champion_state.get('toxin:'+v.uid)))
    for v,count in [(target,2)]+[(v,1) for v in choices[:2]]:
        u.champion_state['toxin:'+v.uid]=u.champion_state.get('toxin:'+v.uid,0)+count
        sim.dot(u,v,_ap(u,'ToxinDamageAP')*count,15,'magic')
        sim.cc(v,'captivated',6 if v.star<u.star else 3)
