"""Taric: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_start, on_attack, on_tick, modify_incoming_damage, on_death, on_kill
from env.combat.engine import distance
CHAMPION_ID = 'DA_Taric19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.77,
 'effect_seconds': 0.258,
 'source_lock_seconds': 4,
 'estimate': True,
 'limitations': [],
 'mana_lock_seconds': 4,
 'source_cast_seconds': 0.77,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'ShieldAmountAP': [275, 275, 350, 500, 500]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Grant <healing>@ShieldAmountAP@&nbsp;(%i:scaleAP%)</healing> Shield to Taric and a nearby damaged ally for 4 seconds.'

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

def on_cast(sim,u,target):
    sim.shield(u, _ap(u, 'ShieldAmountAP'), 4, spell=True)
    choices=[v for v in sim.allies(u) if v is not u and v.hp<v.stat('max_hp')]
    if choices:
        v=min(choices,key=lambda v:(distance(v.pos,u.pos),v.hp/max(1,v.stat('max_hp')),v.uid));sim.shield(v,_ap(u,'ShieldAmountAP'),4)
