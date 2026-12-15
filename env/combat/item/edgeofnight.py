"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def on_damaged_primary(sim,u,cid,source,amount):
    def trigger():
        u.status.clear();sim.cc(u,'untargetable',effect(cid,'UntargetableDuration',1))
        ratio=effect(cid,'MissingHPHeal',1 if cid=='DA_EdgeOfNightRadiant' else 0)
        sim.heal(u,(u.stat('max_hp')-u.hp)*ratio)
    once_threshold(sim,u,cid,effect(cid,'HPPercentageToProcAt'),trigger)
