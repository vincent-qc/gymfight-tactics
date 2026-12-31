"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def start_primary(sim,u,cid,original_hp):
    period=effect(cid,'DawnFrequency') if 'DA_Artifact_AegisOfDawn' in u.items else effect(cid,'Frequency')
    def trigger():
        targets = [v for v in sim.enemies(u) if distance(u.pos, v.pos) <= 1]
        for v in targets:
            value = min(max(0, v.stat('mr')), effect(cid, 'MRSteal'))
            sim.buff(v, 'mr', -value)
            sim.buff(u, 'mr', value)
        damage = u.stat('mr') * effect(cid, 'MRDamagePercent')
        for v in targets:
            sim.damage(u, v, damage, 'magic', proc=False, label='item')
    recur(sim,u,cid,period,trigger)
