"""Hitmaker: documented trait rules; unresolved parts are in audit.data.json."""
from env.combat.trait.helpers import *
TRAIT_ID = 'DA_Hitmaker19'

def apply(sim,u,member,v,counts):
    register(u,TRAIT_ID,member,v)
    if not member:return
    members=[x for x in sim.living(u.team) if TRAIT_ID in traits(x)]
    big=sorted(members,key=lambda x:(-len(x.items),-x.star,-x.stat('ad'),x.uid))[:int(v['NumHitmakers'])]
    sim.buff(u,'ad',u.base_ad*(v['BaseAD']+(v['BonusAD'] if u in big else 0)))
