"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def on_damaged_primary(sim,u,cid,source,amount):
    s=state(u,cid);n=s.get('stacks',0)
    if n>=effect(cid,'MaxStacks'):return
    s['stacks']=n+1;sim.buff(u,'armor',effect(cid,'ArmorPerStack'));sim.buff(u,'mr',effect(cid,'MRPerStack'))
    health=effect(cid,'HealthPerStack')
    sim.buff(u,'max_hp',health)
    grant_current_hp(u,health)
    if n+1==effect(cid,'MaxStacks'):
        def gold():u.items_state['gold_estimate']=u.items_state.get('gold_estimate',0)+1
        gold();recur(sim,u,cid,effect(cid,'GoldFrequency'),gold)
