"""Emo checks adjacent allies once at combat start."""
from env.combat.trait.helpers import distance, register

TRAIT_ID = 'DA_Amumu19_UniqueTrait'
RESISTS = ('BonusArmorMR', 'BonusArmorMRCol2', 'BonusArmorMRCol3')


def apply(sim, u, member, v, counts):
    register(u, TRAIT_ID, member, v)
    if not member or any(ally is not u and distance(u.pos, ally.pos) == 1
                         for ally in sim.living(u.team)):
        return
    bonus = v[RESISTS[u.star - 1]]
    sim.buff(u, 'armor', bonus)
    sim.buff(u, 'mr', bonus)
