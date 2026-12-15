"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def start_primary(sim,u,cid,original_hp):
    u.items_state['heal_shield_received_multiplier']=u.items_state.get('heal_shield_received_multiplier',1)+effect(cid,'HealingShieldingMultiplier')
    sim.shield(u,u.stat('max_hp')*effect(cid,'MaxHealthShieldPercent')/100,effect(cid,'ShieldDuration'))
