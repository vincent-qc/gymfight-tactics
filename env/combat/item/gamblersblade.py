"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def start_primary(sim,u,cid,original_hp):
    bank=u.initial_state.get('gold',0)
    sim.buff(u,'as',u.definition['base_stats']['attack_speed']*effect(cid,'ScalingAttackSpeed')*min(bank,effect(cid,'MaxCoinScaling')))
def on_attack_primary(sim,u,cid,target):
    if sim.rng.random()<effect(cid,'ChanceToDropCoin'):
        u.items_state['gold_estimate']=u.items_state.get('gold_estimate',0)+1
