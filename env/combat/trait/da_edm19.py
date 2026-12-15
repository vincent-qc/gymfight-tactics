"""EDM: documented trait rules; unresolved parts are in audit.data.json."""
from env.combat.trait.helpers import *
TRAIT_ID = 'DA_EDM19'

def apply(sim,u,member,v,counts):
    register(u,TRAIT_ID,member,v)
    if member:u.traits_state['edm_upgraded']=bool(v['UpgradeAbility'])
