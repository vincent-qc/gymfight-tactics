"""Prodigy: documented trait rules; unresolved parts are in audit.data.json."""
from env.combat.trait.helpers import *
TRAIT_ID = 'DA_Prodigy19'

def apply(sim,u,member,v,counts):
    register(u,TRAIT_ID,member,v);sim.buff(u,'mana_regen',v['ProdigyBonusManaRegen' if member else 'AllyBonusManaRegen'])
def on_damage(sim,u,target,amount,label):
    s=get(u,TRAIT_ID)
    if s.get('member') and label=='ability':
        allies=sim.allies(u);ratio=s['variables']['PercentDamageAllyHeal']
        if allies and ratio:sim.heal(min(allies,key=lambda x:x.hp/x.stat('max_hp')),amount*ratio,u)
