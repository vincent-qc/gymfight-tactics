"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def on_cast_primary(sim,u,cid):state(u,cid)['ready']=True
def on_attack_primary(sim,u,cid,target):
    if state(u,cid).pop('ready',False):sim.damage(u,target,effect(cid,'ProcDamage'),'magic',proc=False,label='item')
