"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def start_primary(sim,u,cid,original_hp):sim.buff(u,'range',effect(cid,'BaseRangeIncrease'))
def on_kill_secondary(sim,u,cid,target):sim.buff(u,'range',effect(cid,'RangeIncreaseOnKill'))
