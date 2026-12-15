"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def on_damage_primary(sim,u,cid,target,amount,label):
    if label not in ('attack','ability','passive'):return
    if target.alive and 0<target.hp<target.stat('max_hp')*effect(cid,'ExecuteThreshold'):
        u.items_state['collector_executing']=target.uid
        if hasattr(sim,'execute'):sim.execute(u,target)
        else:sim.damage(u,target,target.hp+1,'true',proc=False,label='execute')
        u.items_state.pop('collector_executing',None)
def on_kill_holder(sim,u,target):
    if u.items_state.get('collector_executing')==target.uid and not target.kernel_state.get('summon'):
        if sim.rng.random()<effect('DA_Artifact_GoldCollector','GoldDropChance'):
            u.items_state['gold_estimate']=u.items_state.get('gold_estimate',0)+1
