"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def on_critical(sim,u,cid,target):
    s=state(u,cid);stacks=[t for t in s.get('stacks',[]) if t>sim.t]
    if len(stacks)<effect(cid,'MaxStacks'):
        stacks.append(round(sim.t + effect(cid, 'BuffDuration'), 8))
        sim.buff(u,'amp',effect(cid,'DABuff'),effect(cid,'BuffDuration'))
    s['stacks']=stacks
