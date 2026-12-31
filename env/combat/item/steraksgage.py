"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def on_damaged_primary(sim,u,cid,source,amount):
    def trigger():
        value=u.stat('max_hp')*effect(cid,'ShieldMaxHealthRatio');duration=effect(cid,'Duration')
        sim.shield(u, value, duration, decay=True)
    once_threshold(sim,u,cid,effect(cid,'MaxHealthProcThreshold'),trigger)

on_deferred_damage = on_damaged_primary
