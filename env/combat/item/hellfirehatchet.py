"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def on_attack_primary(sim,u,cid,target):
    sim.damage(u,target,u.stat('max_hp')*effect(cid,'PercentHPDamage'),'physical',proc=False,label='item')
def update(sim,u,cid):
    missing=max(0,1-u.hp/u.stat('max_hp'))
    dynamic(sim,u,cid,'as',u.definition['base_stats']['attack_speed']*missing/effect(cid,'MissingHealthInterval')*effect(cid,'AttackSpeedPerMissingHealthPercent'))
def on_damaged_primary(sim,u,cid,source,amount):update(sim,u,cid)
def tick_primary(sim,u,cid):update(sim,u,cid)

def tick_continuous(sim,u,cid,dt):tick_primary(sim,u,cid)
