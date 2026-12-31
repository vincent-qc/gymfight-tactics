"""Senna: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_attack, modify_incoming_damage, on_death, on_kill
from env.combat.behavior import ability_ad_multiplier
CHAMPION_ID = 'DA_Senna19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1.199,
 'effect_seconds': 1.199,
 'source_lock_seconds': 1.199,
 'estimate': True,
 'limitations': ['Marks arecaster-owned; cross-Senna markownershipsourceunspecified'],
 'mana_lock_seconds': 1.199,
 'source_cast_seconds': 1.199,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'SpellAD': [175, 175, 265, 450, 450], 'SpellAP': [25, 25, 35, 60, 60]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Blast the target, dealing <physicalDamage>@SpellAD@%&nbsp;(%i:scaleAD%) + @SpellAP@&nbsp;(%i:scaleAP%)</physicalDamage> physical damage and marking them. If they are marked, detonate it instead, dealing 150% of @SpellAD@%&nbsp;(%i:scaleAD%) + @SpellAP@&nbsp;(%i:scaleAP%) damage.\n\nOn detonation or killing a marked enemy, gain 8% Damage Amp until the end of combat.'

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

def _ad(u,key):
    return _n(u,key)*ability_ad_multiplier(u)

def on_start(sim,u):
    sim.buff(u,'mana_regen',2)

def on_cast(sim,u,target):
    if not target.alive:
        return
    key='senna_mark:'+target.uid
    marked=u.champion_state.get(key,False)
    sim.damage(u,target,(_ad(u,'SpellAD')+_ap(u,'SpellAP'))*(1.5 if marked else 1),'physical')
    if marked:
        u.champion_state.pop(key,None);sim.buff(u,'amp',.08)
    else:
        u.champion_state[key]=True
        if not target.alive:u.champion_state.pop(key,None);sim.buff(u,'amp',.08)

def on_tick(sim,u,dt):
    for v in sim.units:
        key='senna_mark:'+v.uid
        if not v.alive and u.champion_state.pop(key,False):sim.buff(u,'amp',.08)
