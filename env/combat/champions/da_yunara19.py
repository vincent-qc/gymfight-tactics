"""Yunara: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_start, on_tick, modify_incoming_damage, on_death, on_kill
from env.combat.behavior import ability_ad_multiplier
CHAMPION_ID = 'DA_Yunara19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0,
 'effect_seconds': 0,
 'source_lock_seconds': 0,
 'estimate': True,
 'limitations': ['Orb hits resolve with the attack. Individual flight times are unknown.'],
 'mana_lock_seconds': 0,
 'source_cast_seconds': 0,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'ADDamage': [14, 14, 21, 33, 33], 'APDamage': [3, 3, 5, 7, 7]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'For the rest of combat, attacks fire an additional orb that deals <physicalDamage>@ADDamage@%&nbsp;(%i:scaleAD%) + @APDamage@&nbsp;(%i:scaleAP%)</physicalDamage> physical damage.'

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

def _ad(u,key):
    return _n(u,key)*ability_ad_multiplier(u)

def on_cast(sim, u, target):
    u.champion_state['orb'] = u.champion_state.get('orb', 0) + 1

def on_attack(sim, u, target):
    for _ in range(u.champion_state.get('orb', 0)):
        if not target.alive:
            break
        sim.damage(u, target, _ad(u, 'ADDamage') + _ap(u, 'APDamage'), 'physical', label='passive')
