"""Sourced URF overtime rules, isolated for calibration and boundary tests.

Riot patch 13.22 establishes ramping and 70% reduction caps. TFTips supplies
multiplicative timing, immediate first stack, movement values and 38s immunity.
See agents/rules.md for the source distinction and remaining client-timing limits.
"""
import math
START = 30.0
END = 45.0
CC_IMMUNITY = 38.0
CC_STATUSES = ('stun', 'root', 'disarm', 'slow', 'taunted')


def state(t):
    stacks = 0 if t < START else min(15, math.floor(t - START + 1e-8) + 1)
    return {'active': START <= t < END, 'stacks': stacks,
            'damage_multiplier': 1.1 ** stacks,
            'attack_speed_multiplier': 1.1 ** stacks,
            'healing_shield_multiplier': max(.3, 1 - .1 * stacks),
            'cc_duration_multiplier': 0.0 if t >= CC_IMMUNITY else max(.3, 1 - .1 * stacks),
            'movement_multiplier': 2.4 if t >= START else 1.0,
            'cc_immune': t >= CC_IMMUNITY}
