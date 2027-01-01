"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import *

def start_primary(sim, u, cid, original_hp):
    from env.combat import augments
    if u.kernel_state.get('summon'):
        return
    for bonus, params, _ in augments.selections(sim, u.team, 'vow'):
        phase = 'start' if sim.t == 0 else 'equip'
        with sim.rule(f'augments.{bonus}.{phase}'):
            augments.boost(sim, u, max_hp=params['hp'])
            u.items_state['mana_gain_multiplier'] = (
                u.items_state.get('mana_gain_multiplier', 1.) + params['mana_gain'])


def start_secondary(sim, u, cid, original_hp):
    sim.gain_mana(u, effect(cid, 'StartingMana'), reason='starting_mana')


def on_damaged_primary(sim,u,cid,source,amount):
    def trigger(max_hp):
        mana(sim,u,effect(cid,'ProcGainMana'));sim.shield(u,max_hp*effect(cid,'ProcShield%MaxHealth'),45)
    once_threshold(sim,u,cid,effect(cid,'Proc%HealthThreshold'),trigger)

on_deferred_damage = on_damaged_primary
