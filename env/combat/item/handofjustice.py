"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def update(sim,u,cid):
    high=u.hp>u.stat('max_hp')*effect(cid,'HealthThreshold')
    dynamic(sim,u,cid,'ad',u.base_ad*effect(cid,'ADBase')*(2 if high else 1))
    dynamic(sim,u,cid,'ap',100*effect(cid,'APBase')*(2 if high else 1))
    dynamic(sim,u,cid,'vamp',effect(cid,'OmnivampBase')*(1 if high else 2))
def start_primary(sim,u,cid,original_hp):update(sim,u,cid)
def on_damaged_secondary(sim,u,cid,source,amount):update(sim,u,cid)
def tick_primary(sim,u,cid):update(sim,u,cid)

def tick_continuous(sim,u,cid,dt):tick_primary(sim,u,cid)

on_deferred_damage = on_damaged_secondary
on_heal = update
