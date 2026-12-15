"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def start_primary(sim,u,cid,original_hp):
    recur(sim,u,cid,1,lambda:sim.buff(u,'as',u.definition['base_stats']['attack_speed']*effect(cid,'ASCounter')/100))
