"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def start_secondary(sim, u, cid, original_hp):
    # Wait for mana gain modifiers in every item slot.
    mana(sim, u, effect(cid, 'StartingMana'))
