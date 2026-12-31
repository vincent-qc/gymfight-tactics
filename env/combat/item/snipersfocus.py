"""Documented item rules from pinned canonical sources; see audit.data.json for limits."""
from env.combat.item.helpers import *

def damage_amp(u, cid, target):
    if distance(u.pos, target.pos) < effect(cid, 'HexesForBuff'):
        return 0.
    return effect(cid, 'DamageAmpIfFar')
