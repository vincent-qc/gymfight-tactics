"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def tick_primary(sim,u,cid):
    count=sum(v.current_target==u.uid for v in sim.enemies(u))
    dynamic(sim,u,cid,'armor',count*effect(cid,'ArmorPerTargetingEnemy'))
    dynamic(sim,u,cid,'mr',count*effect(cid,'MRPerTargetingEnemy'))

def tick_continuous(sim,u,cid,dt):tick_primary(sim,u,cid)

# Target changes and deaths can occur between the holder's turns.
before_damage = tick_primary
