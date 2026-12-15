"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def modify_incoming_damage(sim,u,cid,source,value,kind,label):
    if label=='deferred':return value
    deferred=value*effect(cid,'DamageToDefer');duration=effect(cid,'DamageOverTimeDuration')
    for n in range(1,int(duration/.25)+1):
        def tick(amount=deferred/(duration/.25)):
            if not u.alive:return
            if hasattr(sim,'nonlethal_damage'):sim.nonlethal_damage(source,u,amount,label='deferred')
            else:
                lost=min(max(0,u.hp-1),amount);u.hp-=lost;source.damage+=lost
                sim.emit('damage',source,u,amount=lost,damage_type='true',label='deferred')
        sim.later(n*.25,tick)
    return value-deferred
