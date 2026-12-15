"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def modify_outgoing_damage(sim,u,cid,target,value,kind,label):
    return value*(1+u.stat('amp')+effect(cid,'AmpRatioAgainstTanks'))/(1+u.stat('amp')) if 'Tank' in target.definition['role_source'] else value
