"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def on_damage_primary(sim,u,cid,target,amount,label):
    if label in ('attack','ability','passive'):sim.cc(target,'sunder',effect(cid,'SunderDuration'))
