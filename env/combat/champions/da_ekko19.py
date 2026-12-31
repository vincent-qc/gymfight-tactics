"""Ekko: editable initial combat hypothesis, not client-certified."""
from env.combat.champions import modify_incoming_damage, on_death, on_kill
from env.combat.behavior import attack_plan
CHAMPION_ID = 'DA_Ekko19'
PLAN = {'cast': [{'kind': 'heal',
           'values': [125.0, 150.0, 200.0],
           'targets': 'self',
           'duration': 4,
           'scaling': 'ap',
           'enabled': True},
          {'kind': 'magic',
           'values': [230.0, 345.0, 675.0],
           'targets': 'target',
           'radius': 1,
           'hits': 1,
           'scaling': 'ap',
           'enabled': True}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1.101,
 'estimate': True,
 'limitations': ['Rewind uses health lost after shields and starts one interval after each hit.'],
 'effect_seconds': 0.092,
 'mana_lock_seconds': 1.101,
 'source_cast_seconds': 1.101,
 'source_lock_seconds': 1.101,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'BaseHealAP': [125, 125, 150, 200, 200], 'BaseDamageAP': [230, 230, 345, 675, 675]}

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    attack_plan(sim, u, target, PLAN)

REWIND_INTERVAL = .25
REWIND_TICKS = round(4 / REWIND_INTERVAL)
REWIND_FRACTION = .35


def _collect_rewind(sim, u):
    start = u.champion_state.get('rewind_event_index', 0)
    pending = u.champion_state.setdefault('rewind', [])
    for event in sim.events[start:]:
        if event['kind'] == 'damage' and event.get('target') == u.uid and event['amount'] > 0:
            per_tick = event['amount'] * REWIND_FRACTION / REWIND_TICKS
            pending.append((event['t'] + REWIND_INTERVAL, per_tick, REWIND_TICKS))
    u.champion_state['rewind_event_index'] = len(sim.events)
    return pending


def on_cast(sim, u, target):
    pending = _collect_rewind(sim, u)
    if pending:
        sim.heal(u, sum(amount * ticks for _, amount, ticks in pending), u)
        pending.clear()
    _packet(sim, u, u, 0)
    _packet(sim, u, target, 1)


def on_tick(sim, u, dt):
    active = []
    for due, amount, ticks in _collect_rewind(sim, u):
        if sim.t + 1e-8 >= due:
            sim.heal(u, amount, u)
            due += REWIND_INTERVAL
            ticks -= 1
        if ticks:
            active.append((due, amount, ticks))
    u.champion_state['rewind'] = active


BASE_STATS_OVERRIDES = {}

def _packet(sim, u, target, index, multiplier=1):
    from env.combat.behavior import value
    op = PLAN['cast'][index]
    n = value(u, op) * multiplier
    if op['kind'] == 'heal': return sim.heal(target, n, u)
    if op['kind'] == 'shield': return sim.shield(target, n, op.get('duration', 4))
    return sim.damage(u, target, n, op['kind'])
