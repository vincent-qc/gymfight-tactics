"""Gu Feng combat bonuses scale with the player's level."""
from env.combat.trait.helpers import percent_hp, register

TRAIT_ID = 'DA_Heavenscale19'


def apply(sim, u, member, v, counts):
    state = register(u, TRAIT_ID, member, v)
    if not member:
        return
    allies = [a for a in sim.allies(u) if not a.kernel_state.get('summon')]
    levels = [a.initial_state['player_level'] for a in allies if 'player_level' in a.initial_state]
    if any(type(n) is not int or not 1 <= n <= 11 or n != levels[0] for n in levels):
        raise ValueError('Allied player_level values must agree and be integers from 1 to 11')
    level = levels[0] if levels else min(10, len(allies))
    state.update(player_level=level, level_source='explicit' if levels else 'estimated_from_starting_units')
    bonus = level * v['HeavenscaleStats']
    sim.buff(u, 'ad', u.base_ad * bonus / 100)
    for stat in ('ap', 'armor', 'mr'):
        sim.buff(u, stat, bonus)
    if v['HeavenscaleHPPercent']:
        percent_hp(sim, u, level * v['HeavenscaleHPPercent'])
