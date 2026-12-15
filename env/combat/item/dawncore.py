"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def start_primary(sim,u,cid,original_hp):
    u.stats['max_mana']=max(effect(cid,'MinimumMana'),u.stat('max_mana')-effect(cid,'FlatMaxManaReduction'))
def on_cast_primary(sim,u,cid):
    u.stats['max_mana']=max(effect(cid,'MinimumMana'),u.stat('max_mana')*(1-effect(cid,'ReductionOnSpellcastPercent')/100))
