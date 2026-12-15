"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def on_attack_primary(sim,u,cid,target):
    cap=effect(cid,'MaxStacks');count=min(u.attacks,cap)
    dynamic(sim,u,cid,'ad',u.base_ad*effect(cid,'ADCounter')/100*count)
    if count==cap and not state(u,cid).get('cap'):
        state(u,cid)['cap']=True;sim.buff(u,'as',u.definition['base_stats']['attack_speed']*effect(cid,'Bonus_AS'))
