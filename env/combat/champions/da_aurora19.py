"""Aurora: editable initial combat hypothesis, not client-certified."""
from env.combat.behavior import cast_plan, attack_plan, distance
CHAMPION_ID = 'DA_Aurora19'
PLAN = {'cast': [{'kind': 'magic',
           'values': [320.0, 480.0, 2000.0],
           'targets': 'all',
           'radius': 2,
           'hits': 1,
           'scaling': 'ap',
           'enabled': True},
          {'kind': 'magic',
           'values': [95.0, 145.0, 1500.0],
           'targets': 'all',
           'radius': 1,
           'hits': 1,
           'scaling': 'ap',
           'enabled': True}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.516,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'effect_seconds': 0.019,
 'mana_lock_seconds': 0.516,
 'source_cast_seconds': 0.516,
 'source_lock_seconds': 0.516,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'PrimaryDamageAP': [320, 320, 480, 2000, 2000], 'AOEDamageAP': [95, 95, 145, 1500, 1500]}

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    attack_plan(sim, u, target, PLAN)

def on_cast(sim, u, target):
    ordered=sorted(sim.enemies(u),key=lambda v:(-v.hp,v.uid))
    for v in ordered:_packet(sim,u,v,0 if v in ordered[:2] else 1)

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

def _packet(sim, u, target, index, multiplier=1):
    from env.combat.behavior import value
    op = PLAN['cast'][index]
    n = value(u, op) * multiplier
    if op['kind'] == 'heal': return sim.heal(target, n, u)
    if op['kind'] == 'shield': return sim.shield(target, n, op.get('duration', 4))
    return sim.damage(u, target, n, op['kind'])

def _upgraded(u):
    return bool(u.champion_state.get('heartsteel_upgraded', False))

def _active(sim, u, trait):
    return trait in getattr(sim, 'active_traits', [{}, {}])[u.team]
