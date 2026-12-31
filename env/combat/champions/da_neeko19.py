"""Neeko: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_attack, on_tick, modify_incoming_damage, on_death, on_kill
from env.combat.trait.da_encore19 import projectile_damage
from env.combat.patch19_2 import apply_spell
CHAMPION_ID = 'DA_Neeko19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.8,
 'effect_seconds': 0.233,
 'source_lock_seconds': 0.8,
 'estimate': True,
 'limitations': ['Across-round permanent AP requires supplied state; exact percentage stacking '
                 'basis not independently exported'],
 'mana_lock_seconds': 0.8,
 'source_cast_seconds': 0.8,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'DamageAP': [70, 70, 105, 155, 155]}
apply_spell(CHAMPION_ID, SOURCE_VARIABLES, PLAN)
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Convene the K/DA fan club, throwing 3 confetti streams at the target that each deal <magicDamage>@DamageAP@&nbsp;(%i:scaleAP%)</magicDamage> magic damage. If they kill, permanently gain 1% Ability Power.'

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

def _after(sim,u,delay,fn):
    if delay<=0:
        if u.alive:fn()
    else:sim.later(delay,lambda:fn() if u.alive else None)

def _spacing(count):
    return max(0,PLAN['cast_seconds']-PLAN['effect_seconds'])/max(1,count-1)

def on_start(sim,u):
    sim.buff(u,'mana_regen',2)
    if u.champion_state.get('permanent_ap_percent'):sim.buff(u,'ap',100*u.champion_state['permanent_ap_percent'])

def on_cast(sim,u,target):
    for i in range(3):
        def confetti():
            if not target.alive:return
            alive=target.alive
            projectile_damage(sim,u,target,_ap(u,'DamageAP'),'magic')
            if alive and not target.alive:
                u.champion_state['permanent_ap_percent']=u.champion_state.get('permanent_ap_percent',0)+.01
                sim.buff(u,'ap',u.stat('ap')*.01)
        _after(sim,u,i*_spacing(3),confetti)
