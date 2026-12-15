"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def start_primary(sim,u,cid,original_hp):
    sim.cc(u,'immune',effect(cid,'EffectDuration'))
    recur(sim,u,cid,effect(cid,'StackFrequency'),lambda:sim.buff(u,'as',u.definition['base_stats']['attack_speed']*effect(cid,'StacksToAtkSpdMinusOne')))
