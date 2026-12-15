"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def on_damage_primary(sim,u,cid,target,amount,label):
    allies=sim.allies(u)
    if allies:sim.heal(min(allies,key=lambda v:v.hp/v.stat('max_hp')),amount*effect(cid,'DamageToHealRatio'),u)
