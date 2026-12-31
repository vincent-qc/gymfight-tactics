"""Hitmaker bonus slots and additional Big Shots granted by emblems."""
from env.combat.trait.helpers import register, traits

TRAIT_ID = 'DA_Hitmaker19'
EMBLEM = 'DA_Hitmaker19_Emblem'


def apply(sim, u, member, v, counts):
    state = register(u, TRAIT_ID, member, v)
    if not member:
        return
    # Freeze the ranking before modifying anyone's AD. Item ties use the
    # existing star, AD and UID convention until a client trace resolves them.
    tier = sim.active_traits[u.team][TRAIT_ID]
    if 'big_shots' not in tier:
        members = [x for x in sim.living(u.team) if TRAIT_ID in traits(x)]
        ordinary = [x for x in members if EMBLEM not in x.items]
        ordinary.sort(key=lambda x: (-len(x.items), -x.star, -x.stat('ad'), x.uid))
        selected = ordinary[:int(v['NumHitmakers'])]
        tier['big_shots'] = [x.uid for x in members if EMBLEM in x.items or x in selected]
    state['big_shot'] = u.uid in tier['big_shots']
    bonus = v['BonusAD'] if state['big_shot'] else 0
    sim.buff(u, 'ad', u.base_ad * (v['BaseAD'] + bonus))
