"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def on_attack_primary(sim,u,cid,target):
    if u.attacks%3==0:
        for v in sim.nearest(u)[:int(effect(cid,'NumTargets'))]:
            sim.damage(u,v,effect(cid,'BaseDamage')+u.stat('ap')*effect(cid,'APScalar'),'magic',proc=False,label='item')
