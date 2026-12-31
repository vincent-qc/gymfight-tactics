"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def on_equip(sim,u,cid):
    u.items_state['heal_shield_received_multiplier']=u.items_state.get('heal_shield_received_multiplier',1)+effect(cid,'HealingShieldingMultiplier')

def start_primary(sim,u,cid,original_hp):
    on_equip(sim,u,cid)

def combat_start(sim, u, cid):
    # All opening health and shield modifiers must be active before sizing the shield.
    sim.shield(u,u.stat('max_hp')*effect(cid,'MaxHealthShieldPercent')/100,effect(cid,'ShieldDuration'))
