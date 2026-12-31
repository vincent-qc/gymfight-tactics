"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def start_primary(sim, u, cid, original_hp):
    base_percent_hp(u, effect(cid, 'MaxHealthMultiplierMinusOne'))
def modify_incoming_damage(sim,u,cid,source,value,kind,label):
    return value*effect(cid,'AADamageReduction') if label=='attack' else value
def on_damaged_primary(sim,u,cid,source,amount):
    s=state(u,cid)
    if u.kernel_state.get('last_damage_label')!='attack':return
    if sim.t<s.get('ready',0):return
    s['ready']=sim.t+effect(cid,'Cooldown')
    for target in sim.enemies(u):
        if distance(target.pos,u.pos)<=effect(cid,'HexRange'):
            sim.damage(u,target,effect(cid,'MagicDamageWhenHit'),'magic',proc=False,label='item')
