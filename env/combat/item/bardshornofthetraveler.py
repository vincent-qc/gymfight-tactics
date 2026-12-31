"""Documented item rules from pinned canonical sources; see audit.data.json for limits."""
from env.combat.item.helpers import *

def start_primary(sim,u,cid,original_hp):
    if u.cid!='DA_Bard19':raise ValueError("Bard's Horn can only be equipped by Bard")
    if u.initial_state.get('bard_horn_disabled'):
        return
    u.stats['max_mana']+=130
    u.items_state['bard_horn']=True
