"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def start_primary(sim,u,cid,original_hp):
    if not any(v is not u and distance(v.pos,u.pos)<=1 for v in sim.allies(u)):
        sim.buff(u,'max_hp',effect(cid,'HealthBonus'));sim.buff(u,'ad',u.base_ad*effect(cid,'ADBonus'));sim.buff(u,'ap',100*effect(cid,'APBonus'))
