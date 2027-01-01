"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def start_secondary(sim, u, cid, original_hp):
    sim.gain_mana(u, effect(cid, 'StartingMana'), reason='starting_mana')

def on_damaged_primary(sim,u,cid,source,amount):
    def trigger(max_hp):
        mana(sim,u,effect(cid,'ProcGainMana'));sim.shield(u,max_hp*effect(cid,'ProcShield%MaxHealth'),45)
    once_threshold(sim,u,cid,effect(cid,'Proc%HealthThreshold'),trigger)

on_deferred_damage = on_damaged_primary
