"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def on_cast_primary(sim,u,cid,mana_spent):
    if state(u,cid).get('triggered'):return
    state(u,cid)['triggered']=True;period=effect(cid,'ManaGainPeriod');duration=effect(cid,'CastManaGainDuration')
    for n in range(1,round(duration/period)+1):
        sim.later(n*period,lambda:mana(sim,u,effect(cid,'CastManaGain')*period/duration) if u.alive else None)
