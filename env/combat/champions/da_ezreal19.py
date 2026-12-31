"""Ezreal: source AD/AP detonation and33-percent splash; exact release phases estimated."""
from env.combat.trait.da_encore19 import projectile_damage
from env.combat.behavior import cast_plan, attack_plan, distance
from env.combat.behavior import ability_ad_multiplier
from env.combat.trait.da_heartsteel19 import upgraded
CHAMPION_ID = 'DA_Ezreal19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.666,
 'estimate': True,
 'limitations': ['Mark/detonation flight phases remain approximated by the accepted effect timing; '
                 'damage coefficients and splash relationship are source-backed.'],
 'mana_lock_seconds': 0.666,
 'source_cast_seconds': 0.666,
 'source_lock_seconds': 0.666,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'ADDamage': [200, 200, 300, 460, 460], 'APDamage': [30, 30, 45, 70, 70]}

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    attack_plan(sim, u, target, PLAN)

def on_cast(sim, u, target):
    mult=1.25 if upgraded(sim, u) else 1
    raw=(SOURCE_VARIABLES['ADDamage'][u.star]*ability_ad_multiplier(u)+
         SOURCE_VARIABLES['APDamage'][u.star]*u.stat('ap')/100)*mult
    projectile_damage(sim,u,target,raw,'physical')
    radius=2 if upgraded(sim, u) and u.casts%3==0 else 1
    for v in sim.enemies(u):
        if v is not target and distance(v.pos,target.pos)<=radius:
            projectile_damage(sim,u,v,raw*.33,'physical')

def on_tick(sim, u, dt):
    second = int(sim.t)
    if u.champion_state.get('last_second', -1) == second:
        return
    u.champion_state['last_second'] = second

def modify_incoming_damage(sim, u, amount):
    return amount

def on_death(sim, u):
    return False

def on_kill(sim, u, target):
    pass


BASE_STATS_OVERRIDES = {}

def _active(sim, u, trait):
    return trait in getattr(sim, 'active_traits', [{}, {}])[u.team]
