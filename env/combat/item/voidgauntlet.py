"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def on_death(sim,u,cid):
    if state(u,cid).get('death_triggered'):return False
    state(u,cid)['death_triggered']=True
    rate=effect(cid,'HealthStoreInitial')+effect(cid,'HealthStoreTickAmount')*min(int(sim.t/effect(cid,'HealthStoreInterval')),effect(cid,'MaxTime'))
    # A lethal retaliation can leave its source at zero HP pending death resolution.
    targets=[v for v in sim.enemies(u) if v.hp>0 and distance(u.pos,v.pos)<=4]
    for v in targets:sim.damage(u,v,u.stat('max_hp')*rate/max(1,len(targets)),'magic',proc=False,label='item')
    return False
