"""Syndra: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_attack, on_tick, modify_incoming_damage, on_death, on_kill
from env.combat.engine import distance
CHAMPION_ID = 'DA_Syndra19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.19,
 'effect_seconds': 0.105,
 'source_lock_seconds': 0.19,
 'estimate': True,
 'limitations': ['Behind usesdistance-from-caster halfspace approximation; projectiletravel '
                 'omitted'],
 'mana_lock_seconds': 0.19,
 'source_cast_seconds': 0.19,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'PrimaryDamageAP': [350, 350, 525, 850, 850], 'SecondaryDamageAP': [110, 110, 165, 265, 265]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Spike a volleyball at target, dealing <magicDamage>@PrimaryDamageAP@&nbsp;(%i:scaleAP%)</magicDamage> magic damage. It bounces to an enemy behind them with the least items, dealing <magicDamage>@SecondaryDamageAP@&nbsp;(%i:scaleAP%)</magicDamage> magic damage.'

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

def on_start(sim,u):
    sim.buff(u,'mana_regen',2)

def on_cast(sim,u,target):
    sim.damage(u,target,_ap(u,'PrimaryDamageAP'),'magic')
    choices=[v for v in sim.enemies(u) if v is not target and distance(u.pos,v.pos)>=distance(u.pos,target.pos)]
    if choices:
        v=min(choices,key=lambda v:(len(v.items),distance(v.pos,target.pos),v.uid));sim.damage(u,v,_ap(u,'SecondaryDamageAP'),'magic')
