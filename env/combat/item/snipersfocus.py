"""Documented item rules from pinned canonical sources; see audit.data.json for limits."""
from env.combat.item.helpers import *

def modify_outgoing_damage(sim,u,cid,target,value,kind,label):
    if distance(u.pos,target.pos)<effect(cid,'HexesForBuff'):return value
    return value*(1+u.stat('amp')+effect(cid,'DamageAmpIfFar'))/(1+u.stat('amp'))
