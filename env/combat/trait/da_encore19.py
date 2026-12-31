"""Encore: documented trait rules; unresolved parts are in audit.data.json."""
from env.combat.trait.helpers import *
TRAIT_ID = 'DA_Encore19'

def apply(sim,u,member,v,counts):
    register(u,TRAIT_ID,member,v)
    if member:u.traits_state['encore']=v['RecastEffectiveness']
# Projectile repetition belongs to the owning champion's projectile packets.

def on_cast(sim,u):pass


def projectile_amounts(u, raw):
    """19.2 RecastEffectiveness. Assume one simultaneous copy per damaging
    projectile, same target and full disc count. No extra casts, CC or moves.
    """
    yield raw
    scale = u.traits_state.get('encore', 0)
    if scale:
        yield raw * scale


def projectile_damage(sim, u, victim, raw, kind, **kwargs):
    for amount in projectile_amounts(u, raw):
        if not victim.alive:
            break
        sim.damage(u, victim, amount, kind, **kwargs)
