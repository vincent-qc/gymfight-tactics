"""Frontman: documented trait rules; unresolved parts are in audit.data.json."""
from env.combat.trait.helpers import *
TRAIT_ID = 'DA_Frontman19'

def apply(sim,u,member,v,counts):
    s=register(u,TRAIT_ID,member,v);hp(sim,u,v['AllyMaxHealth'])
    if member:
        percent_hp(sim,u,v['TitanPreCast'])
def on_cast(sim,u):
    s=get(u,TRAIT_ID)
    if s.get('member') and not s.get('cast'):
        s['cast']=True;v=s['variables'];percent_hp(sim,u,v['TitanPostCast']-v['TitanPreCast'])
