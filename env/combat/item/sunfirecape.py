"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def start_primary(sim,u,cid,original_hp):
    base_percent_hp(u, effect(cid, 'MaxHealthMultiplierMinusOne'))
    def trigger():
        targets=[v for v in sim.nearest(u) if distance(v.pos,u.pos)<=effect(cid,'BurnWoundRange')]
        if targets:burn(sim,u,cid,targets[0],effect(cid,'BurnPercent')/100,effect(cid,'BurnWoundDuration'))
    recur(sim,u,cid,effect(cid,'BurnWoundFrequency'),trigger)
