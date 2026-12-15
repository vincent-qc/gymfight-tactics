"""Pentakill: documented trait rules; unresolved parts are in audit.data.json."""
from env.combat.trait.helpers import *
TRAIT_ID = 'DA_Pentakill19'

def apply(sim,u,member,v,counts):
    register(u,TRAIT_ID,member,v)
    if member:sim.buff(u,'ad',u.base_ad*v['ADAP']);sim.buff(u,'ap',100*v['ADAP'])
