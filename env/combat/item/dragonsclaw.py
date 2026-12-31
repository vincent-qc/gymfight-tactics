"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def start_primary(sim,u,cid,original_hp):
    base_percent_hp(u, effect(cid, 'MaxHealthMultiplierMinusOne'))
    recur(sim,u,cid,2,lambda:sim.heal(u,u.stat('max_hp')*effect(cid,'PercentHealthHeal')))
