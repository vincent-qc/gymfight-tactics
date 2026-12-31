"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def on_damaged_primary(sim,u,cid,source,amount):
    def trigger(_max_hp):
        duration=effect(cid,'InvulnerableDuration')
        sim.cc(u,'untargetable',duration);sim.cc(u,'immune',duration);sim.cc(u,'invulnerable',duration)
    once_threshold(sim,u,cid,effect(cid,'HealthRatioThreshold'),trigger)

on_deferred_damage = on_damaged_primary
