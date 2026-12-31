"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def on_damage_primary(sim,u,cid,target,amount,label):
    if u.kernel_state.get('last_damage_kind')!='magic':return
    s=state(u,cid);key='dot_'+target.uid
    if label in ('dot','burn'):
        if sim.t<s.get(key,0):return
        s[key]=round(sim.t+effect(cid,'DOTCooldown'),8)
    if target.stat('mr')<=0:mana(sim,u,effect(cid,'ManaGain'))
    else:sim.buff(target,'mr',-min(target.stat('mr'),effect(cid,'MagicResistShred')))
