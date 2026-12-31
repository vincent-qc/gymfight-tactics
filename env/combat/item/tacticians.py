"""Tactician item gold rolls. The match inventory owns team size."""
from env.combat.item.helpers import effect, state


def _roll(sim, u, cid):
    copy = state(u, cid)
    if copy.get('rolled'):
        return
    copy['rolled'] = True
    if sim.rng.random() < effect(cid, '%ChanceToDropGold'):
        u.items_state['gold_estimate'] = u.items_state.get('gold_estimate', 0) + 1
        sim.emit('item_gold', u, item=cid, amount=1)


def start_primary(sim, u, cid, original_hp):
    if cid == 'DA_TacticiansCape':
        sim.later(effect(cid, 'DelayToTrigger'), lambda: u.alive and _roll(sim, u, cid))


def on_death(sim, u, cid):
    if cid == 'DA_TacticiansShield':
        _roll(sim, u, cid)
    return False


def on_victory(sim, u, cid):
    if cid == 'DA_TacticiansCrown':
        _roll(sim, u, cid)
