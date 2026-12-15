"""Documented item rules from the pinned canonical catalog; see audit.json for limits."""
from env.combat.item.helpers import *

def modify_shield(sim,u,cid,value,duration):
    convert=value*effect(cid,'ShieldConversionPercent');sim.buff(u,'max_hp',convert);u.hp+=convert
    return value-convert
