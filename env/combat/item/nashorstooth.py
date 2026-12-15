"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def on_attack_primary(sim,u,cid,target):
    extra=effect(cid,'ManaPerAttack_BonusOnCrit',effect(cid,'ManaPerAttack_BonusCritical',0)) if u.kernel_state.get('last_attack_critical',False) else 0
    mana(sim,u,effect(cid,'ManaPerAttack')+extra)
