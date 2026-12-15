"""Arcanist: documented trait rules; unresolved parts are in audit.data.json."""
from env.combat.trait.helpers import *
TRAIT_ID = 'DA_Arcanist19'

def apply(sim,u,member,v,counts):
    register(u,TRAIT_ID,member,v);sim.buff(u,'ap',100*v['ArcanistAP' if member else 'NonArcanistAP'])
