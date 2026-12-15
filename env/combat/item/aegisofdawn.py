"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def start_primary(sim,u,cid,original_hp):
    period=effect(cid,'DuskBonusFrequency') if 'DA_Artifact_AegisOfDusk' in u.items else effect(cid,'AOEFrequency')
    def trigger():
        for v in sim.enemies(u):
            if distance(u.pos,v.pos)<=1:
                value=min(max(0,v.stat('armor')),effect(cid,'ArmorSteal'))
                sim.buff(v,'armor',-value);sim.buff(u,'armor',value)
        # Heal amount is '?' in source. Do not invent it.
    recur(sim,u,cid,period,trigger)
