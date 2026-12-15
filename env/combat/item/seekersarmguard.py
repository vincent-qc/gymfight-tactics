"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def on_kill_secondary(sim,u,cid,target):
    sim.buff(u,'armor',effect(cid,'TakedownArmor'));sim.buff(u,'mr',effect(cid,'TakedownMagicResist'));sim.buff(u,'ap',100*effect(cid,'TakedownAbilityPower'))
