"""Olaf: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_start, on_cast, modify_incoming_damage, on_kill
CHAMPION_ID = 'DA_Olaf19'
PLAN = {'cast': [],
 'passive': None,
 'passive_params': {'ticks': 9, 'refill_interval': .1, 'drain_delay': 2., 'drain_interval': .5,
             'fraction': .22},
 'passive_only': True,
 'revive_retarget_seconds': .7,
 'cast_seconds': 1.501,
 'effect_seconds': 0.501,
 'source_lock_seconds': 1.501,
 'estimate': True,
 'limitations': ['Refill, drain and enemy retarget timing are estimates.'],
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

def on_tick(sim, u, dt):
    due = u.champion_state.get('olaf_next_drain')
    if due is None:
        return
    passive = PLAN['passive_params']
    interval = passive['drain_interval']
    while u.alive and sim.t + 1e-8 >= due:
        u.hp = max(0., u.hp - passive['fraction'] * interval * u.stat('max_hp'))
        due += interval
        u.champion_state['olaf_next_drain'] = due
        if not u.hp:
            sim.die(u, None)


def on_death(sim, u):
    if u.champion_state.get('olaf_revived'):
        return False
    passive = PLAN['passive_params']
    u.champion_state['olaf_revived'] = True
    u.champion_state['olaf_next_drain'] = sim.t + passive['drain_delay']
    values = sim.parameter_values.get(u.cid, {})
    delay = values.get('revive_retarget_seconds', PLAN['revive_retarget_seconds'])
    u.status['attack_deprioritized'] = round(sim.t + delay, 8)
    lock = values.get('cast_seconds', PLAN['cast_seconds'])
    u.next_action = max(u.next_action, sim.t + lock)
    u.attack_generation += 1
    u.attack_launch_id = None
    u.action_kind = 'revive'

    # Check Wound on each pulse. The first one must work at zero HP.
    def refill():
        if u.alive:
            maximum = u.stat('max_hp')
            amount = maximum / passive['ticks'] * (1 - sim.status_strength(u, 'wound', .33))
            u.hp = min(maximum, u.hp + amount)

    u.hp = 0.
    refill()
    sim.buff(u, 'as', _base_as(u))
    sim.emit('revive', u)
    for i in range(1, passive['ticks']):
        sim.later(i * passive['refill_interval'], refill, boundary=True)
    return True
