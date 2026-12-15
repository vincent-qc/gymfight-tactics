"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def on_attack_primary(sim,u,cid,target):sim.damage(u,target,effect(cid,'OnHitDamage'),'magic',proc=False,label='item')
def on_damage_primary(sim,u,cid,target,amount,label):
    if u.kernel_state.get('last_damage_kind')=='magic':sim.heal(u,amount*effect(cid,'MagicVampPercent')/100,u)
