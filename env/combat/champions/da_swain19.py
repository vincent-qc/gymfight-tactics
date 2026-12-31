"""Swain: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_start, on_attack, modify_incoming_damage, on_death, on_kill
from env.combat.engine import distance
CHAMPION_ID = 'DA_Swain19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1.361,
 'effect_seconds': 0.618,
 'source_lock_seconds': 1.361,
 'estimate': True,
 'limitations': ['First pulse assumed one interval after transformation.'],
 'mana_lock_seconds': 1.361,
 'source_cast_seconds': 1.361,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'MaxHealthGainAP': [220, 220, 275, 400, 400],
 'DamagePassiveTransformed': [20, 20, 30, 48, 48],
 'HealAPForSubsequentCasts': [275, 275, 350, 475, 475],
 'DamageIncreaseForSubsequentCasts': [5, 5, 8, 12, 12]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Enter Demon Form, gaining @MaxHealthGainAP@&nbsp;(%i:scaleAP%) max Health and dealing <magicDamage>@DamagePassiveTransformed@&nbsp;(%i:scaleAP%)</magicDamage> magic damage to adjacent enemies every second. Subsequent casts heal @HealAPForSubsequentCasts@&nbsp;(%i:scaleAP%) and increase damage by @DamageIncreaseForSubsequentCasts@&nbsp;(%i:scaleAP%).'

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

def _area(sim,u,center,radius):
    return [v for v in sim.enemies(u) if distance(v.pos,center)<=radius]

PULSE_SECONDS = .5

def on_cast(sim,u,target):
    if not u.champion_state.get('swain_demon'):
        u.champion_state['swain_demon']=True;n=_ap(u,'MaxHealthGainAP')
        sim.buff(u,'max_hp',n);sim.heal(u,n,u)
        u.champion_state['swain_bonus_damage']=0
        u.champion_state['swain_pulse'] = sim.t + PULSE_SECONDS
    else:
        sim.heal(u,_ap(u,'HealAPForSubsequentCasts'),u)
        u.champion_state['swain_bonus_damage']+=_ap(u,'DamageIncreaseForSubsequentCasts')

def on_tick(sim,u,dt):
    if not u.champion_state.get('swain_demon'):
        return
    if sim.t + 1e-8 < u.champion_state['swain_pulse']:
        return
    u.champion_state['swain_pulse'] += PULSE_SECONDS
    damage = _ap(u, 'DamagePassiveTransformed') + u.champion_state['swain_bonus_damage']
    for v in _area(sim, u, u.pos, 1):
        sim.damage(u, v, damage * PULSE_SECONDS, 'magic', label='passive')
