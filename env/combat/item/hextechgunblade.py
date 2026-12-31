"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def on_damage_primary(sim,u,cid,target,amount,label):
    from env.combat.augments import selections
    # Select both recipients before either heal changes the health ordering.
    allies = sorted((v for v in sim.allies(u) if v.hp > 0), key=lambda v: v.hp / v.stat('max_hp'))
    healing = amount * effect(cid, 'DamageToHealRatio')
    if allies:
        sim.heal(allies[0], healing, u)
    if len(allies) > 1:
        for bonus, params, _ in selections(sim, u.team, 'gunblade'):
            with sim.rule(f'augments.{bonus}.heal'):
                sim.heal(allies[1], healing * params['effectiveness'], u)
