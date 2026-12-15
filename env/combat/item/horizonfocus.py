"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def on_stun(sim,u,cid,target):
    sim.damage(u,target,target.stat('max_hp')*effect(cid,'HealthPercentDamage'),'magic',proc=False,label='item')
