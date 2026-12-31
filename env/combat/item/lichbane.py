"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def on_cast_primary(sim,u,cid,mana_spent):state(u,cid)['ready']=True
def on_attack_primary(sim,u,cid,target):
    if state(u,cid).pop('ready',False):
        # Riot 19.2 gives 175 in stages 1 and 2, then +100 per stage through 6.
        damage = effect(cid,'ProcDamage') + 100 * max(0, min(sim.stage, 6) - 2)
        sim.damage(u,target,damage,'magic',proc=False,label='item')
