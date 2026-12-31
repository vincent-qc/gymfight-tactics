"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def on_damaged_primary(sim,u,cid,source,amount):
    def trigger():
        value=u.stat('max_hp')*effect(cid,'ShieldMaxHealthRatio');duration=effect(cid,'Duration')
        sim.shield(u,value,duration)
        if not u.shields:return
        shield=u.shields[-1]
        # Conversion and received-shield modifiers change the amount that must decay.
        decrement = shield[1] * sim.dt / duration
        def decay():
            if not any(s is shield for s in u.shields):return
            shield[1]=max(0,shield[1]-decrement)
            if shield[1]>0:sim.later(sim.dt,decay)
        sim.later(sim.dt,decay)
    once_threshold(sim,u,cid,effect(cid,'MaxHealthProcThreshold'),trigger)

on_deferred_damage = on_damaged_primary
