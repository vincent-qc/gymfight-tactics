"""Per-combat engineering ranges for unresolved mechanics, not measured posteriors."""
import hashlib
import random
from env.combat.timing import PROFILES
from env.combat.reference import POLICY


def sample(seed, units):
    # A separate stream leaves crits, loot and other game randomness untouched.
    rng = random.Random(f'domain:{seed}')
    effects, launches, curves = {}, {}, {}
    for cid in sorted({unit.cid for unit in units}):
        unit = next(unit for unit in units if unit.cid == cid)
        plan = unit.module.PLAN
        profile = PROFILES[cid]['cast']
        if profile.get('hitSeconds') is None and not plan.get('passive_only'):
            base = plan.get('effect_seconds', plan['cast_seconds'])
            width = max(.05, .2 * base)
            effects[cid] = rng.uniform(max(0., base - width), base + width)
        if cid == 'DA_Jhin19' and profile.get('attackLaunchFraction') is None:
            launches[cid] = rng.uniform(.1, .3)
        if cid in POLICY['cast_speed']:
            curves[cid] = rng.uniform(.8, 1.2)
    # ponytail: heuristic ranges; revise here when discriminating clips bound them.
    return {'effect_seconds': effects, 'attack_launch_fraction': launches,
            'cast_curve_exponent': curves, 'target_tie_salt': rng.getrandbits(64)}


def target_key(sim, unit):
    if not sim.domain_randomization:
        return unit.uid
    # Only the last tie changes. Hex, role and surface-distance priorities stay fixed.
    return hashlib.sha256(f"{sim.domain['target_tie_salt']}:{unit.uid}".encode()).digest()
