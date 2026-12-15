"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def start_primary(sim,u,cid,original_hp):
    recur(sim,u,cid,effect(cid,'RegenTickRate'),lambda:sim.heal(u,(u.stat('max_hp')-u.hp)*effect(cid,'MissingHealthRegen')/100))
