"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def on_attack_primary(sim,u,cid,target):
    value=u.stat('max_hp')*effect(cid,'PercentHealthBonusDamage')+u.stat('ad')*effect(cid,'PercentADBonusDamage')
    for v in sim.enemies(u):
        if distance(v.pos,target.pos)<=1:sim.damage(u,v,value,'physical',proc=False,label='item')
