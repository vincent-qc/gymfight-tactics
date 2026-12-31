"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def on_attack_primary(sim,u,cid,target):
    value = u.stat('max_hp') * effect(cid, 'PercentHPDamage')
    for victim, scale in getattr(u, '_item_hits', ((target, 1),)):
        sim.damage(u, victim, value * scale, 'physical', proc=False, label='item')
def update(sim,u,cid):
    missing=max(0,1-u.hp/u.stat('max_hp'))
    dynamic(sim,u,cid,'as',u.definition['base_stats']['attack_speed']*missing/effect(cid,'MissingHealthInterval')*effect(cid,'AttackSpeedPerMissingHealthPercent'))
def on_damaged_secondary(sim,u,cid,source,amount):update(sim,u,cid)
def tick_primary(sim,u,cid):update(sim,u,cid)

def tick_continuous(sim,u,cid,dt):tick_primary(sim,u,cid)

on_deferred_damage = on_damaged_secondary
on_heal = update
