"""Documented item rules from the pinned canonical catalog; see audit.data.json for limits."""
from env.combat.item.helpers import effect


def start_primary(sim, u, cid, original_hp):
    u.targeting_roster = sim.units
    bonus = u.items_state.setdefault('resist_per_attacker', {'armor': 0., 'mr': 0.})
    bonus['armor'] += effect(cid, 'ArmorPerTargetingEnemy')
    bonus['mr'] += effect(cid, 'MRPerTargetingEnemy')
