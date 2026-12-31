"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def on_attack_primary(sim,u,cid,target):
    # Riot patch 18.2 table retained in the Set 19 TFT Tools item index.
    by_stage = (effect(cid, 'OnHitDamage'), 45, 65, 85, 100)
    damage = by_stage[max(0, min(sim.stage, 6) - 2)]
    for victim, scale in getattr(u, '_item_hits', ((target, 1),)):
        sim.damage(u,victim,damage*scale,'magic',proc=False,label='item')
def on_damage_primary(sim,u,cid,target,amount,label):
    if u.kernel_state.get('last_damage_kind')=='magic':sim.heal(u,amount*effect(cid,'MagicVampPercent')/100,u)
