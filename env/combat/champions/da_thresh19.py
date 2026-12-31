"""Thresh: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_start, on_attack, modify_incoming_damage, on_death, on_kill
from env.combat.patch19_2 import apply_spell
from env.combat.engine import distance
CHAMPION_ID = 'DA_Thresh19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1,
 'effect_seconds': 1.0,
 'source_lock_seconds': 4,
 'estimate': True,
 'limitations': ['Steal usesone-secondticks; exactfractionaldraincadenceunknown'],
 'mana_lock_seconds': 4,
 'source_cast_seconds': 1,
 'channel_seconds': 3,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'APHealBase': [320, 320, 440, 2000, 2000], 'APHealthToSteal': [50, 50, 75, 1000, 1000]}
apply_spell(CHAMPION_ID, SOURCE_VARIABLES, PLAN)
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Passive: Every 6 seconds, Captivate the farthest enemy who is not already Captivated for 12 seconds.\n\nActive: Heal @APHealBase@&nbsp;(%i:scaleAP%). Then drain @APHealthToSteal@&nbsp;(%i:scaleAP%) max Health from up to 3 nearby enemies over 3 seconds. While draining, gain 15% Durability.\n\nCaptivated enemies grant bonuses to Classical champions.'

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

def _after(sim,u,delay,fn):
    if delay<=0:
        if u.alive:fn()
    else:sim.later(delay,lambda:fn() if u.alive else None)

def _period(u,key,period,dt):
    elapsed=u.champion_state.get(key,0)+dt
    if elapsed+1e-8>=period:
        u.champion_state[key]=elapsed-period;return True
    u.champion_state[key]=elapsed;return False

def on_cast(sim,u,target):
    sim.heal(u,_ap(u,'APHealBase'),u);sim.buff(u,'durability',.15,3)
    choices=sim.nearest(u)[:3]
    for i in range(3):
        def drain():
            for v in choices:
                if not v.alive:continue
                n=min(_ap(u,'APHealthToSteal')/3,max(0,v.stat('max_hp')-1))
                sim.buff(v,'max_hp',-n);v.hp=min(v.hp,v.stat('max_hp'))
                sim.buff(u,'max_hp',n);sim.heal(u,n,u)
        _after(sim,u,i+1,drain)

def on_tick(sim,u,dt):
    if _period(u,'thresh_captivate',6,dt):
        choices=[v for v in sim.enemies(u) if v.status.get('captivated',0)<=sim.t]
        if choices:sim.cc(max(choices,key=lambda v:distance(v.pos,u.pos)),'captivated',12)
