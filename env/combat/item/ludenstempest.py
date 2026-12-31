"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def on_kill_secondary(sim,u,cid,target):
    overkill=target.kernel_state.get('fatal_overkill',0)
    victims=sorted(sim.nearest(u),key=lambda v:(distance(v.pos,target.pos),v.uid))[:int(effect(cid,'NumProjectiles'))]
    for v in victims:sim.damage(u,v,effect(cid,'BonusFlatDamage')+overkill*effect(cid,'OverkillDamageRatio'),'magic',proc=False,label='item')
