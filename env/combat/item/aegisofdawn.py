"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def start_primary(sim,u,cid,original_hp):
    period=effect(cid,'DuskBonusFrequency') if 'DA_Artifact_AegisOfDusk' in u.items else effect(cid,'AOEFrequency')
    def trigger():
        for v in sim.enemies(u):
            if distance(u.pos,v.pos)<=1:
                value=min(max(0,v.stat('armor')),effect(cid,'ArmorSteal'))
                sim.buff(v,'armor',-value);sim.buff(u,'armor',value)
        # TFT Tools and Little Buddy Bot list 20% in Set 19. The per-stage
        # curve is unpublished, so retain that base rate for every stage.
        sim.heal(u, u.stat('armor') * effect(cid, 'StageScalingMultiplier'), u)
    recur(sim,u,cid,period,trigger)
