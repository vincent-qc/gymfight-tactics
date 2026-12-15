"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def start_primary(sim,u,cid,original_hp):
    hats=state(u,cid).get('hats',u.initial_state.get('hats',0))
    state(u,cid)['hats']=hats
    sim.buff(u,'ad',u.base_ad*effect(cid,'ADPerStack')*hats);sim.buff(u,'ap',100*effect(cid,'APPerStack')*hats)
def on_kill_secondary(sim,u,cid,target):
    state(u,cid)['hats']=state(u,cid).get('hats',0)+1
    sim.buff(u,'ad',u.base_ad*effect(cid,'ADPerStack'));sim.buff(u,'ap',100*effect(cid,'APPerStack'))
def on_death(sim,u,cid):
    state(u,cid)['hats']=int(state(u,cid).get('hats',0)*(1-effect(cid,'PercentLossOnDeath')))
    return False
