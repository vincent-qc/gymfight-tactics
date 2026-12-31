"""Slayer: documented trait rules; unresolved parts are in audit.data.json."""
from env.combat.trait.helpers import *
TRAIT_ID = 'DA_Mosher19'

def update(sim,u):
    s=get(u,TRAIT_ID)
    if not s.get('member'):return
    v=s['variables'];mult=1+max(0,1-u.hp/u.stat('max_hp'))*v['IncreaseMaxBasedOnMissingHealth']
    dynamic(sim,u,s,'as',u.definition['base_stats']['attack_speed']*v['AttackSpeed']*mult)
    dynamic(sim,u,s,'vamp',v['Omnivamp']*mult)
def apply(sim,u,member,v,counts):register(u,TRAIT_ID,member,v);update(sim,u)
def on_damaged(sim,u,source,amount):update(sim,u)
def on_tick(sim,u,dt):update(sim,u)

on_heal = update
on_deferred_damage = on_damaged
