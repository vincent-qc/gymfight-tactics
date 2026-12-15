"""True Damage: documented trait rules; unresolved parts are in audit.data.json."""
from env.combat.trait.helpers import *
TRAIT_ID = 'DA_TrueDamage19'

def apply(sim,u,member,v,counts):register(u,TRAIT_ID,member,v)
def on_damage(sim,u,target,amount,label):
    s=get(u,TRAIT_ID)
    if not s.get('member') or label not in ('attack','ability','passive'):return
    if u.initial_state.get('true_damage_side')=='A':
        sim.damage(u,target,amount*s['variables']['SideB_BonusTDPercent'],'true',proc=False,label='trait_true_damage')

def on_attack(sim,u,target):pass
