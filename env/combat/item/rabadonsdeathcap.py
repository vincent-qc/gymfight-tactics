"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def start_primary(sim,u,cid,original_hp):
    u.items_state['ap_multiplier']=u.items_state.get('ap_multiplier',1)+effect(cid,'APMultiplierMinusOne')
