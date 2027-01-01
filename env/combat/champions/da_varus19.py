"""Varus: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_attack, on_tick, modify_incoming_damage, on_death, on_kill
from env.combat.trait.da_encore19 import projectile_amounts
from env.combat.engine import distance
from env.combat.behavior import ability_ad_multiplier
CHAMPION_ID = 'DA_Varus19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1,
 'effect_seconds': 0.428,
 'source_lock_seconds': 1,
 'estimate': True,
 'limitations': ['Assume the Encore volley retargets the nearest eligible enemy if the first '
                 'volley kills its primary target. Both volleys resolve at the same time.'],
 'mana_lock_seconds': 1,
 'source_cast_seconds': 1,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'DamageAP': [30, 30, 45, 70, 70], 'DamageAD': [245, 245, 370, 590, 590]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Fire a hail of arrows, dealing <physicalDamage>@DamageAP@&nbsp;(%i:scaleAP%) + @DamageAD@%&nbsp;(%i:scaleAD%)</physicalDamage> physical damage to the target and 50% of @DamageAP@&nbsp;(%i:scaleAP%) + @DamageAD@%&nbsp;(%i:scaleAD%) damage to adjacent enemies. 20% Slow them for 4 seconds.\n\nSlow: Reduce Attack Speed'

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

def _ad(u,key):
    return _n(u,key)*ability_ad_multiplier(u)

def _area(sim,u,center,radius):
    return [v for v in sim.enemies(u) if distance(v.pos,center)<=radius]

def on_start(sim,u):
    sim.buff(u,'mana_regen',2)

def on_cast(sim, u, target):
    damage = _ad(u, 'DamageAD') + _ap(u, 'DamageAP')
    primary_alive = target.alive
    hit = {}
    for i, amount in enumerate(projectile_amounts(u, damage)):
        # Estimate the new center only if the first volley killed its target.
        if i and primary_alive and not target.alive:
            candidates = sim.nearest(u, role_priority=True)
            if not candidates:
                break
            target = candidates[0]
        for v in _area(sim, u, target.pos, 1):
            sim.damage(u, v, amount if v is target else amount * .5, 'physical')
            hit[v.uid] = v
    for v in hit.values():
        sim.cc(v, 'slow', 4, source=u, magnitude=.2)
