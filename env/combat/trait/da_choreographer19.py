"""Choreographer: documented trait rules; unresolved parts are in audit.data.json."""
from env.combat.trait.helpers import *
TRAIT_ID = 'DA_Choreographer19'

def apply(sim,u,member,v,counts):
    register(u,TRAIT_ID,member,v);mult=v['ChoreographerPercentMult'] if member else 1
    front=u.pos[0] in ((2,3) if u.team==0 else (4,5))
    if front:sim.shield(u,v['Shield']*mult,45)
    else:sim.buff(u,'amp',v['DamageAmp']*mult)
