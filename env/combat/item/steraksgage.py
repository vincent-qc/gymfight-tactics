"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def on_damaged_primary(sim,u,cid,source,amount):
    def trigger():
        value=u.stat('max_hp')*effect(cid,'ShieldMaxHealthRatio');duration=effect(cid,'Duration')
        sim.shield(u,value,duration)
        shield=u.shields[-1] if u.shields else None
        def decay():
            if shield is not None and shield in u.shields:shield[1]=max(0,shield[1]-value*.05/duration)
            if shield is not None and shield in u.shields:sim.later(.05,decay)
        sim.later(.05,decay)
    once_threshold(sim,u,cid,effect(cid,'MaxHealthProcThreshold'),trigger)
