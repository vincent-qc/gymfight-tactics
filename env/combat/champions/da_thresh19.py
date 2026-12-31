"""Thresh: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_start, on_attack, modify_incoming_damage, on_death, on_kill
from env.combat.patch19_2 import apply_spell
from env.combat.engine import distance
from env.combat.trait.da_virtuosos19 import captivated_until
CHAMPION_ID = 'DA_Thresh19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1,
 'effect_seconds': 1.0,
 'source_lock_seconds': 4,
 'estimate': True,
 'limitations': ['First drain assumed one tick after the cast effect.'],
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

DRAIN_TICK_SECONDS = 0.25

def _period(u,key,period,dt):
    elapsed=u.champion_state.get(key,0)+dt
    if elapsed+1e-8>=period:
        u.champion_state[key]=elapsed-period;return True
    u.champion_state[key]=elapsed;return False

def on_cast(sim, u, target):
    duration = PLAN['channel_seconds']
    ticks = round(duration / DRAIN_TICK_SECONDS)
    sim.heal(u, _ap(u, 'APHealBase'), u)
    sim.buff(u, 'durability', .15, duration)
    choices = sim.nearest(u)[:3]

    def drain():
        if not u.alive:
            return
        for v in choices:
            if not v.alive:
                continue
            n = min(_ap(u, 'APHealthToSteal') / ticks, max(0, v.stat('max_hp') - 1))
            if n <= 0:
                continue
            sim.buff(v, 'health_drained', n)
            v.hp = min(v.hp, v.stat('max_hp'))
            sim.buff(u, 'max_hp', n)
            sim.heal(u, n, u)

    for i in range(1, ticks + 1):
        sim.later(i * DRAIN_TICK_SECONDS, drain)

def on_tick(sim,u,dt):
    if _period(u,'thresh_captivate',6,dt):
        choices=[v for v in sim.enemies(u) if captivated_until(sim, v) <= sim.t]
        if choices:sim.cc(max(choices,key=lambda v:distance(v.pos,u.pos)),'captivated',12)
