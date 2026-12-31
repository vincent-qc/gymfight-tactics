"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def on_attack_primary(sim,u,cid,target):
    value=u.stat('max_hp')*effect(cid,'PercentHealthBonusDamage')+u.stat('ad')*effect(cid,'PercentADBonusDamage')
    for victim, scale in getattr(u, '_item_hits', ((target, 1),)):
        for v in sim.enemies(u):
            if distance(v.pos,victim.pos)<=1:sim.damage(u,v,value*scale,'physical',proc=False,label='item')
