"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def modify_incoming_damage(sim,u,cid,source,value,kind,label):
    high=u.hp>u.stat('max_hp')*effect(cid,'MaxHealthThreshold')
    bonus=(effect(cid,'HighHealthIncomingDmgMod',effect(cid,'HighHealthIncDmgMod',0)) if high else effect(cid,'LowHealthIncDmgMod'))/100
    durability=min(.9,max(0,u.stat('durability')))
    return value*(1-min(.9,max(0,durability+bonus)))/(1-durability)
