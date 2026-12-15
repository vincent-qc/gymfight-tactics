"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def start_primary(sim,u,cid,original_hp):u.items_state['move_speed_multiplier']=u.items_state.get('move_speed_multiplier',1)*(1+effect(cid,'MovementSpeedIncrease')/500)
def filter_status(sim,u,cid,key):return key not in ('slow','wound','burn')
