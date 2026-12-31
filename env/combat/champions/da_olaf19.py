"""Olaf: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_start, on_cast, modify_incoming_damage, on_kill
CHAMPION_ID = 'DA_Olaf19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': True,
 'cast_seconds': 1.501,
 'effect_seconds': 0.501,
 'source_lock_seconds': 1.501,
 'estimate': True,
 'limitations': ['Instant refill and continuous drain remain estimates. Exact refill duration and drain cadence are unresolved.'],
 'mana_lock_seconds': 1.501,
 'source_cast_seconds': 1.501,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'HealPerAutoAP': [12, 12, 16, 25, 25]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Passive: On attack, heal @HealPerAutoAP@&nbsp;(%i:scaleAP%) + 1%&nbsp;(%i:scaleHealth%) max Health.\n\nOn death, instead heal to full and gain 100% Attack Speed, but continuously lose 22% max Health each second.'

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

def _base_as(u):
    return getattr(u,'base_as',u.stats['as'])

def on_attack(sim,u,target):
    sim.heal(u,_ap(u,'HealPerAutoAP')+.01*u.stat('max_hp'),u)

def on_tick(sim,u,dt):
    # Queued lethal hits can resolve at this timestamp before the passive ticks.
    if u.champion_state.get('olaf_revived') and sim.t > u.champion_state.get('olaf_revived_at', -1):
        u.hp=max(0,u.hp-.22*u.stat('max_hp')*dt)
        if u.hp==0:sim.die(u,None)

def on_death(sim,u):
    if not u.champion_state.get('olaf_revived'):
        u.champion_state['olaf_revived']=True
        u.champion_state['olaf_revived_at']=sim.t
        u.hp=u.stat('max_hp')
        sim.buff(u,'as',_base_as(u));sim.emit('revive',u);return True
    return False
