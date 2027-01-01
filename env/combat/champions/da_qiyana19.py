"""Qiyana: source equations and explicit local combat behavior. See audit_second.data.json."""
from random import Random

from env.combat.champions import on_attack, modify_incoming_damage, on_death, on_kill
from env.combat.projectiles import dash_to_target
from env.lib.hex import distance
from env.combat.behavior import ability_ad_multiplier
CHAMPION_ID = 'DA_Qiyana19'
PLAN = {'cast': [],
 'passive': None,
 'passive_params': {'ring_seconds': 1.5, 'gold_chance': [.1, .1, .2]},
 'passive_only': False,
 'cast_seconds': 1.501,
 'effect_seconds': 0.401,
 'source_lock_seconds': 1.501,
 'estimate': True,
 'limitations': ['Independent ring draws use the combat clock. Cast pauses or resets are unverified.',
                 'Line geometry and dash endpoint approximated.'],
 'mana_lock_seconds': 1.501,
 'source_cast_seconds': 1.501,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'DamageAP': [30, 30, 45, 70, 70], 'DamageAD': [210, 210, 315, 475, 475]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = "Passive: Qiyana's ring changes color periodically, giving her Ability bonus effects.\n\nActive: Dash to strike enemies in a line, dealing <physicalDamage>@DamageAP@&nbsp;(%i:scaleAP%) + @DamageAD@%&nbsp;(%i:scaleAD%)</physicalDamage> physical damage to the target and 50% of @DamageAP@&nbsp;(%i:scaleAP%) + @DamageAD@%&nbsp;(%i:scaleAD%) to other enemies hit.\n\nRed: Deal 20% bonus damage.\nGreen: Heal for <healing>20%</healing> of damage dealt.\nBlue: Refund 10 Mana.\nGold: Gain 1 gold and randomly use another effect."

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

def _ad(u,key):
    return _n(u,key)*ability_ad_multiplier(u)

def _line(sim,u,target):
    span=distance(u.pos,target.pos)
    return [v for v in sim.enemies(u) if distance(u.pos,v.pos)+distance(v.pos,target.pos)<=span+1]


RING_EFFECTS = ('red', 'green', 'blue')


def on_start(sim, u):
    if 'ring_color' not in u.champion_state:
        u.champion_state['ring_phase'] = -1
        on_tick(sim, u, 0)


def on_tick(sim, u, dt):
    state = u.champion_state
    if 'ring_phase' not in state:
        return
    phase = int((sim.t + 1e-8) / PLAN['passive_params']['ring_seconds'])
    if phase == state['ring_phase']:
        return
    # Independent of attack order, timestep and the shared combat RNG.
    rng = Random(f'{sim.seed}:qiyana:{u.uid}:{phase}')
    gold_chance = PLAN['passive_params']['gold_chance'][u.star - 1]
    state['ring_phase'] = phase
    state['ring_color'] = 'gold' if rng.random() < gold_chance else rng.choice(RING_EFFECTS)


def on_cast_start(sim, u, target):
    u.champion_state['cast_ring_color'] = u.champion_state['ring_color']


def on_cast(sim, u, target):
    state = u.champion_state
    color = state.pop('cast_ring_color', state['ring_color'])
    if color == 'gold':
        state['gold_estimate'] = state.get('gold_estimate', 0) + 1
        color = Random(f'{sim.seed}:qiyana-gold:{u.uid}:{u.casts}').choice(RING_EFFECTS)
    damage = (_ap(u, 'DamageAP') + _ad(u, 'DamageAD')) * (1.2 if color == 'red' else 1)
    lost = 0
    for v in _line(sim, u, target):
        lost += sim.damage(u, v, damage if v is target else damage * .5, 'physical')
    if color == 'green':
        sim.heal(u, .2 * lost, u)
    elif color == 'blue':
        sim.gain_mana(u, 10, u, reason='qiyana_blue', ignore_lock=True)
    dash_to_target(sim, u, target, 'qiyana_dash')
