"""Jhin: editable initial combat hypothesis, not client-certified."""
from env.combat.champions import modify_incoming_damage, on_death, on_kill, on_tick
from env.combat.trait.da_encore19 import projectile_damage
from env.combat.behavior import cast_plan, value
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
BASE_STATS_BY_STAR = {'attack_speed': (.84, .84, 1.04)}
SEQUENCES_TO_ASCEND = (3, 3, 1)
MIN_PIERCE_FACTOR = .4

def converted_stat(u, key, total):
    # Convert positive AS from stats and live buffs, not slows or overtime.
    if key == 'as':
        return min(u.base_as, total)
    bonus = u.stats['as'] + sum(n for _, k, n in u.buffs if k == 'as') - u.base_as
    conversion = .8 * max(0, bonus) / u.base_as
    opening = min(conversion, u.champion_state.get('opening_conversion', 0.))
    # Later stacks scale the attack after the initial speed conversion.
    return total + u.base_ad * (conversion + opening * (conversion - opening))


def on_start(sim, u):
    u.champion_state['opening_conversion'] = .8 * max(0., u.stats['as'] / u.base_as - 1.)
    u.champion_state['violins'] = 0
    u.champion_state['sequences'] = 0


def on_attack(sim, u, target):
    state = u.champion_state
    if 'violin_damage' not in state:
        # The summoned instruments retain their initial damage.
        state['violin_damage'] = SOURCE_VARIABLES['ViolinDamageAD'][u.star] * ability_ad_multiplier(u)
        state['fourth_damage'] = value(u, PLAN['passive'])
    victims = [target]
    threshold = SEQUENCES_TO_ASCEND[u.star - 1]
    ascended = state['sequences'] >= threshold
    state['violins'] = 3 if ascended else u.attacks % 4
    if ascended:
        # The basic attack already hit the selected target. Continue through
        # enemies behind it with a floor on the remaining damage.
        line = ray_hits(sim, u, u.pos, target.pos, width=.20, attacks=True)
        origin = xy(u.pos)
        reach = math.dist(origin, xy(target.pos))
        victims.extend(v for v in line if v is not target and math.dist(origin, xy(v.pos)) > reach)
    fourth = u.attacks % 4 == 0
    for i, victim in enumerate(victims):
        factor = max(MIN_PIERCE_FACTOR, .4 ** i)
        if i:
            sim.damage(u, victim, u.stat('ad') * factor, 'physical', label='attack')
        critical = u.kernel_state.get('last_attack_critical', False)
        for _ in range(state['violins']):
            projectile_damage(sim, u, victim, state['violin_damage'] * factor,
                              'physical', label='passive', crit_result=critical)
        sim.cc(victim, 'captivated', 4)
        if fourth:
            projectile_damage(sim, u, victim, state['fourth_damage'] * factor,
                              'physical', label='passive', can_crit=True)
    if fourth:
        state['sequences'] += 1
        if state['sequences'] == threshold:
            sim.buff(u, 'range', 99)


def on_cast(sim, u, target):
    cast_plan(sim, u, target, PLAN)

BASE_STATS_OVERRIDES = {}
