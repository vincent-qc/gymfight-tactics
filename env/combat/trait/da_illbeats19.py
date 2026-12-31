"""Illbeats mixer. Supply state.illbeats_mix on any ally as [HP, AD, AP, gold]."""
from env.combat.trait.helpers import percent_hp, register
TRAIT_ID = 'DA_Illbeats19'

# https://www.tftiq.com/en/tables/illbeats-mixer
# The final gold entry follows Riot's explicit cap instead of the table's 24.2%.
HEALTH = (0, 1.8, 3.6, 5.2, 6.8, 8.4, 10, 11.6, 13.2, 14.6, 16)
AD = (0, 3.5, 7, 10.2, 13.4, 16.2, 19, 21.5, 24, 26, 28)
AP = (0, 3.2, 6.4, 9.4, 12.4, 14.9, 17.4, 19.7, 22, 24, 26)
GOLD = (0, 3, 6, 8.6, 11.2, 13.6, 15.8, 18, 20.2, 22.2, 24)


def apply(sim, u, member, v, counts):
    state = register(u, TRAIT_ID, member, v)
    selected = [a.initial_state['illbeats_mix'] for a in sim.living(u.team)
                if 'illbeats_mix' in a.initial_state]
    # Without a supplied choice, split decibels evenly across combat stats.
    # This is a simulated planning policy, not a claim about client defaults.
    q, r = divmod(v['Remix'], 3)
    mix = selected[0] if selected else [q + (r > 0), q + (r > 1), q, 0]
    if (not isinstance(mix, (tuple, list)) or len(mix) != 4 or
            any(type(x) is not int or not 0 <= x <= v['MaxRemixPerChannel'] for x in mix)
            or sum(mix) > v['Remix'] or any(x != mix for x in selected)):
        raise ValueError('Invalid or conflicting Illbeats decibel allocation')
    h, ad, ap, gold = mix
    factor = v['StatMult'] * (1 if member else v['SelflessStatMult'])
    state.update(mix=list(mix), gold_chance=GOLD[gold] * factor / 100)
    percent_hp(sim, u, HEALTH[h] * factor / 100)
    sim.buff(u, 'ad', u.base_ad * AD[ad] * factor / 100)
    sim.buff(u, 'ap', AP[ap] * factor)
