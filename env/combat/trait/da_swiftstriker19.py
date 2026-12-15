"""Swiftstriker: documented trait rules; unresolved parts are in audit.data.json."""
from env.combat.trait.helpers import *
TRAIT_ID = 'DA_Swiftstriker19'

def apply(sim,u,member,v,counts):
    s=register(u,TRAIT_ID,member,v);sim.buff(u,'as',u.definition['base_stats']['attack_speed']*v['TeamAS'])
    if member:
        def stack():
            n=s.get('stacks',0)
            if n<v['Stacks']:s['stacks']=n+1;sim.buff(u,'as',u.definition['base_stats']['attack_speed']*v['SwiftieAS'])
        recur(sim,u,TRAIT_ID,v['Period'],stack)
