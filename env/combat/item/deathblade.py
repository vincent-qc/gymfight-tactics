"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def start_primary(sim,u,cid,original_hp):
    u.items_state['ad_multiplier']=u.items_state.get('ad_multiplier',1)+effect(cid,'ADMultiplierMinusOne')
def on_kill_holder(sim,u,target):pass
