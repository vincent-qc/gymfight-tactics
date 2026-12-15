"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def start_primary(sim,u,cid,original_hp):
    duration=effect(cid,'OnBattleStartEffectDuration')
    sim.buff(u,'armor',effect(cid,'ArmorOnBattleStart'),duration)
    sim.buff(u,'mr',effect(cid,'MagicResistOnBattleStart'),duration)
def tick_primary(sim,u,cid):
    for target in sim.enemies(u):
        if distance(target.pos,u.pos)<=effect(cid,'HexRange'):sim.cc(target,'sunder',1.05)
