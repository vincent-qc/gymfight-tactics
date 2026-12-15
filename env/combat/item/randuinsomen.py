"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def start_primary(sim,u,cid,original_hp):
    for ally in sim.allies(u):
        if distance(ally.pos,u.pos)<=1:sim.buff(ally,'armor',33);sim.buff(ally,'mr',33)
