"""Prodigy Emblem: proportional health growth from the fixed mana cost."""
from env.combat.item.helpers import effect, percent_hp


def on_cast_primary(sim, u, cid):
    # The combat kernel spends max_mana on a cast. Partial-block rounding is unverified.
    spent = u.stat('max_mana')
    percent_hp(sim, u, spent / effect(cid, 'PerXManaSpent') * effect(cid, 'HealthGainPercent'))
