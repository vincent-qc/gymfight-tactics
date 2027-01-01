"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def start_secondary(sim, u, cid, original_hp):
    sim.gain_mana(u, effect(cid, 'StartingMana'), reason='starting_mana')
