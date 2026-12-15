"""Rising Star: documented trait rules; unresolved parts are in audit.data.json."""
from env.combat.trait.helpers import *
TRAIT_ID = 'DA_Seraphine19_RisingStarTrait'

def apply(sim,u,member,v,counts):
    register(u,TRAIT_ID,member,v)
