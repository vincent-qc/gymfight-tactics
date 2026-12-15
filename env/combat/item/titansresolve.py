"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def stack(sim,u,cid):
    s=state(u,cid);n=s.get('stacks',0);cap=effect(cid,'MaxStacks')
    if n>=cap:return
    s['stacks']=n+1;sim.buff(u,'ad',u.base_ad*effect(cid,'ADAPPerStack'));sim.buff(u,'ap',100*effect(cid,'ADAPPerStack'))
    if n+1==cap:
        percent_hp(sim,u,effect(cid,'MaxHPFullStacksMinusOne'));sim.cc(u,'immune',45)
def on_attack_primary(sim,u,cid,target):stack(sim,u,cid)
def on_damaged_primary(sim,u,cid,source,amount):stack(sim,u,cid)
