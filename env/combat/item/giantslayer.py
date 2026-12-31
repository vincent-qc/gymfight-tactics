"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def damage_amp(u, cid, target):
    return effect(cid, 'AmpRatioAgainstTanks') if 'Tank' in target.definition['role_source'] else 0.
