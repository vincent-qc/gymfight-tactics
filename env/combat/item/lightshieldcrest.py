"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def shield(sim,u,cid,target):
    sim.shield(target,(u.stat('armor')+u.stat('mr'))*effect(cid,'PercentHealthShield'),effect(cid,'AllyShieldDuration'))
def start_primary(sim,u,cid,original_hp):
    def trigger():
        allies=sim.allies(u)
        if allies:shield(sim,u,cid,min(allies,key=lambda v:v.hp/v.stat('max_hp')))
    recur(sim,u,cid,effect(cid,'ShieldFrequency'),trigger)
def on_death(sim,u,cid):
    for ally in sim.allies(u):
        if ally is not u:shield(sim,u,cid,ally)
    return False
