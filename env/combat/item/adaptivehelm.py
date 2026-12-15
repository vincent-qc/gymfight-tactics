"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def start_primary(sim,u,cid,original_hp):
    u.items_state['mana_gain_multiplier']=u.items_state.get('mana_gain_multiplier',1)+effect(cid,'ManaMultiplierFromAllSources')
    if any(role in u.definition['role_source'] for role in ('Tank','Fighter')):
        sim.buff(u,'armor',effect(cid,'ArmorForTanksAndFighters'))
        sim.buff(u,'mr',effect(cid,'MRForTanksAndFighters',effect(cid,'MRForTanksandFighters',0)))
    else:
        sim.buff(u,'ad',u.base_ad*effect(cid,'ADForOthers'));sim.buff(u,'ap',100*effect(cid,'APForOthers'))
