"""Documented item rules from pinned canonical sources; see audit.data.json for limits."""
from env.combat.item.helpers import *

def start_primary(sim,u,cid,original_hp):
    def ascend():
        if not u.alive:return
        percent_hp(sim,u,effect(cid,'HealthMultiplierBuff'))
        sim.buff(u,'mana_regen',effect(cid,'ManaGen'));sim.buff(u,'amp',effect(cid,'DamageAmpBuff'))
    sim.later(effect(cid,'DelayBeforeBuff'),ascend)
