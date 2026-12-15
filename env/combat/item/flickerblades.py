"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def on_attack_primary(sim,u,cid,target):
    sim.buff(u,'as',u.definition['base_stats']['attack_speed']*effect(cid,'StackingAttackSpeedMinusOne'))
    if u.attacks%effect(cid,'AttacksPerADAPBuff')==0:
        sim.buff(u,'ad',u.base_ad*effect(cid,'StackingAttackDamage'));sim.buff(u,'ap',100*effect(cid,'StackingAbilityPower'))
