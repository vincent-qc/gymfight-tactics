"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def start_primary(sim, u, cid, original_hp):
    base_percent_hp(u, effect(cid, 'HealthMaxMultiplierMinusOne'))
