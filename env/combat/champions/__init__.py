"""One editable behavior module per source roster identity."""


def _no_effect(sim, unit, *args):
    """Default event handler for champions with no reaction to this event."""


on_start = on_attack = on_cast = on_tick = on_kill = _no_effect


def modify_incoming_damage(sim, u, amount):
    return amount


def on_death(sim, u):
    return False
