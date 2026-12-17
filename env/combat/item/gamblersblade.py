"""Live-bank scaling from the pinned tooltip; pickup timing remains approximated.

A replay may provide state.gold_observations=[{'t':2,'gold':8}, ...] on one
friendly actor for externally observed sales/spending. No video-specific bank
values are hardcoded here; generated gold keeps its existing payout counters.
"""
from env.combat.item.helpers import *


def tick_continuous(sim,u,cid,dt=0):
    bank=max(0,min(sim.current_gold(u.team),effect(cid,'MaxCoinScaling')))
    desired=u.base_as*effect(cid,'ScalingAttackSpeed')*bank
    dynamic(sim,u,cid,'as',desired)
    state(u,cid)['bank_gold']=sim.current_gold(u.team)


def start_primary(sim,u,cid,original_hp):
    tick_continuous(sim,u,cid)


def on_attack_primary(sim,u,cid,target):
    if sim.rng.random()<effect(cid,'ChanceToDropCoin'):
        u.items_state['gold_estimate']=u.items_state.get('gold_estimate',0)+1
        tick_continuous(sim,u,cid)
