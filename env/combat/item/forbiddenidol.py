"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def modify_shield(sim,u,cid,value,duration):
    convert=value*effect(cid,'ShieldConversionPercent')
    sim.grant_max_health(u, convert)
    return value-convert
