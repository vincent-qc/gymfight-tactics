"""Frontman scales equipped health before flat team bonuses."""
from env.combat.trait.helpers import get, hp, register

TRAIT_ID = 'DA_Frontman19'


def apply(sim, u, member, v, counts):
    state = register(u, TRAIT_ID, member, v)
    hp(sim, u, v['AllyMaxHealth'])
    if member:
        basis = u.items_state.get('equipped_health', u.base_hp)
        sim.grant_max_health(u, basis * v['TitanPreCast'])
        state['cast_bonus'] = basis * (v['TitanPostCast'] - v['TitanPreCast'])


def on_cast(sim, u):
    bonus = get(u, TRAIT_ID).pop('cast_bonus', 0)
    if bonus:
        sim.grant_max_health(u, bonus)
