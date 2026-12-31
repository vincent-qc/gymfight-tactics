"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def start_primary(sim,u,cid,original_hp):
    base_percent_hp(u, effect(cid, 'HealthMaxPercentMinusOne'))
    sim.cc(u, 'immune', 45)
    u.items_state['move_speed_multiplier']=u.items_state.get('move_speed_multiplier',1)*effect(cid,'MovementSlow')
    u.items_state['pull_target_to_melee']=True
