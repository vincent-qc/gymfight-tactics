"""Graves: editable initial combat hypothesis, not client-certified."""
from env.combat.behavior import cast_plan, attack_plan, distance
import math
from env.combat.projectiles import dash_to_target, ray_hits
CHAMPION_ID = 'DA_Graves19'
PLAN = {'cast': [{'kind': 'physical',
           'values': [47.0, 70.0, 360.0],
           'targets': 'target',
           'radius': 1,
           'hits': 10,
           'scaling': 'ad_ratio',
           'terms': [{'values': [42, 63, 325], 'scaling': 'ad_ratio'},
                     {'values': [5, 7, 35], 'scaling': 'ap'}],
           'enabled': True}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'mana_lock_seconds': 0,
 'source_cast_seconds': 0,
 'source_lock_seconds': 0,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'ADDamage': [42, 42, 63, 325, 325], 'APDamage': [5, 5, 7, 35, 35]}

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    if u.champion_state.get('empowered_attacks', 0) <= 0:
        return
    dash_to_target(sim, u, target, 'graves_dash')
    # Five first-contact rays. Width and spread are estimates.
    bullets = [ray_hits(sim, u, u.pos, target.pos, angle=math.radians(angle),
                        width=.27, length=2.5, attacks=True)[:1]
               for angle in (-32, -16, 0, 16, 32)]
    # 19.2 OnHitEffectivenessPerBullet. A ray that misses has no on-hit.
    u._item_hits = tuple((hit[0], .40) for hit in bullets if hit)
    for victim, _ in u._item_hits:
        _packet(sim, u, victim, 0)
    u.champion_state['empowered_attacks'] -= 1
    if not u.champion_state['empowered_attacks']:
        u.champion_state['replace_basic_attack'] = False
        sim.buff(u, 'as', -u.champion_state.pop('attack_window_as', 0))


def on_cast(sim, u, target):
    u.champion_state['empowered_attacks'] = 2
    u.champion_state['replace_basic_attack'] = True
    if not u.champion_state.get('attack_window_as'):
        bonus = u.base_as * 1.25
        sim.buff(u, 'as', bonus)
        u.champion_state['attack_window_as'] = bonus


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
    if u.champion_state.get('empowered_attacks',0)>0:u.champion_state['empowered_attacks']+=1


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
