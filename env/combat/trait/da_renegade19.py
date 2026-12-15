"""Renegade: documented trait rules; unresolved parts are in audit.data.json."""
from env.combat.trait.helpers import *
TRAIT_ID = 'DA_Renegade19'

def apply(sim,u,member,v,counts):
    register(u,TRAIT_ID,member,v)
    if member:
        sim.buff(u,'crit',v['CritChance']);sim.buff(u,'crit_mult',v['CritDamage']);sim.buff(u,'durability',v['Durability'])
        u.traits_state['ability_crit']=True
        if u.items_state.get('precision_count',0):sim.buff(u,'crit_mult',.1)
        u.traits_state['precision_count']=1
