"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def start_primary(sim,u,cid,original_hp):
    u.items_state['precision_count']=u.items_state.get('precision_count',0)+1
    if u.items_state['precision_count']>1:sim.buff(u,'crit_mult',.1)
    u.items_state['ability_crit']=True
