"""Encore: documented trait rules; unresolved parts are in audit.data.json."""
from env.combat.trait.helpers import *
TRAIT_ID = 'DA_Encore19'

def apply(sim,u,member,v,counts):
    register(u,TRAIT_ID,member,v)
    if member:u.traits_state['encore']=v['RecastEffectiveness']
# Projectile repetition belongs to the owning champion's projectile packets.

def on_cast(sim,u):pass
