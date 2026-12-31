"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def on_damaged_primary(sim,u,cid,source,amount):
    def trigger():
        sim.shield(u,u.stat('max_hp')*effect(cid,'ShieldMaxHealthRatio'),effect(cid,'Duration'))
        sim.buff(u,'vamp',effect(cid,'AdditionalOmnivamp'))
    once_threshold(sim,u,cid,effect(cid,'ThresholdMaxHealthRatio'),trigger)

on_deferred_damage = on_damaged_primary
