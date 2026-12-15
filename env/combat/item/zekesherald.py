"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def start_primary(sim,u,cid,original_hp):
    for ally in sim.allies(u):
        if ally.pos[0]==u.pos[0] and distance(ally.pos,u.pos)<=2:sim.buff(ally,'as',ally.definition['base_stats']['attack_speed']*.33)
