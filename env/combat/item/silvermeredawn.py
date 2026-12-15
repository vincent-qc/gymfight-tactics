"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def start_primary(sim,u,cid,original_hp):u.items_state['attack_speed_lock']=effect(cid,'AttackSpeedCap')
def filter_status(sim,u,cid,key):return key!='stun'
def on_attack_primary(sim,u,cid,target):sim.cc(target,'stun',effect(cid,'StunDuration'))
