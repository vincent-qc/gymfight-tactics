"""Jhin: editable initial combat hypothesis, not client-certified."""
from env.combat.trait.da_encore19 import projectile_damage
from env.combat.behavior import cast_plan, attack_plan, distance, value
import math
from env.combat.projectiles import ray_hits
from env.combat.behavior import ability_ad_multiplier
from env.lib.hex import xy
CHAMPION_ID = 'DA_Jhin19'
PLAN = {'cast': [],
 'passive': {'every': 4,
             'kind': 'physical',
             'values': [94, 141, 848],
             'scaling': 'ad_ratio',
             'terms': [{'values': [80, 120, 744], 'scaling': 'ad_ratio'},
                       {'values': [14, 21, 104], 'scaling': 'ap'}],
             'enabled': True},
 'passive_only': True,
 'cast_seconds': 0.836,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'mana_lock_seconds': 0.836,
 'source_cast_seconds': 0.836,
 'source_lock_seconds': 0.836,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'ViolinDamageAD': [25, 25, 38, 124, 124],
 '4thShotDamageAD': [80, 80, 120, 744, 744],
 '4thShotDamageAP': [14, 14, 21, 104, 104]}

def converted_stat(u, key, total):
    # Convert positive AS from stats and live buffs, not slows or overtime.
    if key == 'as':
        return min(u.base_as, total)
    bonus = u.stats['as'] + sum(n for _, k, n in u.buffs if k == 'as') - u.base_as
    return total + u.base_ad * .8 * max(0, bonus) / u.base_as


def on_start(sim, u):
    u.champion_state['violins'] = 0
    u.champion_state['sequences'] = 0


def on_attack(sim, u, target):
    state = u.champion_state
    state['violins'] += 1
    victims = [target]
    if state['sequences'] >= 3:
        # The basic attack already hit the selected target. Continue through
        # enemies behind it, losing 60% of the remaining damage per contact.
        line = ray_hits(sim, u, u.pos, target.pos, width=.20, attacks=True)
        origin = xy(u.pos)
        reach = math.dist(origin, xy(target.pos))
        victims.extend(v for v in line if v is not target and math.dist(origin, xy(v.pos)) > reach)
    fourth = u.attacks % 4 == 0
    violin = SOURCE_VARIABLES['ViolinDamageAD'][u.star] * ability_ad_multiplier(u)
    for i, victim in enumerate(victims):
        factor = .4 ** i
        if i:
            sim.damage(u, victim, u.stat('ad') * factor, 'physical', label='attack')
        for _ in range(state['violins']):
            # Treat violin and bonus fourth-shot packets as ability projectiles.
            projectile_damage(sim, u, victim, violin * factor, 'physical', label='passive')
        sim.cc(victim, 'captivated', 4)
        if fourth:
            projectile_damage(sim, u, victim, value(u, PLAN['passive']) * factor, 'physical', label='passive')
    if fourth:
        state['sequences'] += 1
        if state['sequences'] <= 3:
            state['violins'] = 0
        if state['sequences'] == 3:
            sim.buff(u, 'range', 99)


def on_cast(sim, u, target):
    cast_plan(sim, u, target, PLAN)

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
