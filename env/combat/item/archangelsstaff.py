"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def start_primary(sim,u,cid,original_hp):
    recur(sim,u,cid,effect(cid,'Period'),lambda:sim.buff(u,'ap',effect(cid,'APStack')))
