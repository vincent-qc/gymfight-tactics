"""Prodigy Emblem: proportional health growth from mana spent."""
from env.combat.item.helpers import effect, percent_hp


def on_cast_primary(sim, u, cid, mana_spent):
    if mana_spent:
        percent_hp(sim, u, mana_spent / effect(cid, 'PerXManaSpent') * effect(cid, 'HealthGainPercent'))
