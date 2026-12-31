"""Dawncore discounts the next cast without raising low or non-mana costs."""
from env.combat.item.helpers import effect


def discount(u, cid, reduction):
    current = u.stat('max_mana')
    if current > effect(cid, 'MinimumMana'):
        u.stats['max_mana'] -= min(reduction, current - effect(cid, 'MinimumMana'))


def start_primary(sim, u, cid, original_hp):
    discount(u, cid, effect(cid, 'FlatMaxManaReduction'))


def on_cast_secondary(sim, u, cid):
    # Mana-spent effects such as Prodigy must see the original price first.
    discount(u, cid, u.stat('max_mana') * effect(cid, 'ReductionOnSpellcastPercent') / 100)
