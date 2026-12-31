"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def tick_aura(sim,u,cid):
    sim.resist_aura(u, 'shred', effect(cid, 'HexRange'))
def on_enemy_cast(sim,u,cid,enemy,mana_spent):
    if mana_spent and distance(enemy.pos,u.pos)<=effect(cid,'HexRange'):
        sim.damage(u,enemy,mana_spent*effect(cid,'EnemyCastManaAsDamagePercent'),'magic',proc=False,label='item')
