"""Combat priors. Fixed parameters are implicit in replays unless overridden."""
import hashlib
import importlib
import math
import random

from env.combat import augments, heroes
from env.combat.distributions import beta, categorical, draw, lognormal, support, uniform
from env.combat.timing import PROFILES, RECOVERY_FRACTIONS
from env.combat.reference import POLICY

RANGED_REACH_BONUS = .1
OPENING_APPROACH_HEX = 1.


def timing_priors(cid, plan):
    profile = PROFILES[cid]['cast']
    base = plan.get('effect_seconds', plan['cast_seconds'])
    effect = uniform(base, base)
    if profile.get('hitSeconds') is None and not plan.get('passive_only'):
        width = max(.05, .2 * base)
        effect = uniform(max(0., base - width), base + width)
    launch = profile.get('attackLaunchFraction')
    unlock = profile.get('attackUnlockFraction')
    unlock = 1. if unlock is None else unlock
    windup = beta(launch or 0., high=unlock or 1.)
    if cid == 'DA_Jhin19' and launch is None:
        windup = beta(.2, .2 / math.sqrt(12), low=.1, high=.3)
    earliest_unlock = max(support(windup))
    # Preserve historical draw order for the three existing engineering ranges.
    return {
        'effect_seconds': effect,
        'attack_launch_fraction': windup,
        'cast_curve_exponent': uniform(.8, 1.2) if cid in POLICY['cast_speed'] else uniform(1., 1.),
        'attack_unlock_fraction': beta(unlock, low=earliest_unlock if earliest_unlock < 1. else 0.),
        'recovery_fraction': beta(RECOVERY_FRACTIONS.get(cid, 1.)),
        'ranged_reach_bonus_hex': lognormal(RANGED_REACH_BONUS),
        'opening_approach_hex': lognormal(OPENING_APPROACH_HEX),
        'target_tie': categorical(['seeded', 'stable'], [1, 0]),
        'base_radius_hex': lognormal(.25),
        'step_seconds': lognormal(.25),
        'ranged_chase_seconds': lognormal(.25),
        'cast_seconds': lognormal(plan['cast_seconds']),
        'mana_lock_seconds': lognormal(plan['mana_lock_seconds']),
        'channel_seconds': lognormal(plan.get('channel_seconds', 0)),
    }


# Use the mechanic's units, not the Python type of a particular balance value.
_COUNTS = {'attacks', 'targets', 'count', 'ticks', 'dust_ticks', 'attack_range',
           'range', 'hits', 'hits_default', 'axes', 'extra_axes_per_cast', 'secondary_targets',
           'max_members', 'dash_range', 'recast_range', 'secondary_range', 'radius',
           'BaseComboMoves', 'ShroudHexRadius', 'AOEHexRadius', 'every', 'PassiveNumAllies', 'PassiveNumEnemies'}
_FRACTIONS = {'fraction', 'combined_health_fraction', 'health_fraction', 'crit',
              'execute', 'execute_threshold', 'rescue_threshold', 'durability', 'vamp',
              'missing_hp', 'hurt', 'effectiveness'}


def _prior(path, value):
    field = next(key for key in reversed(path.split('.')) if not key.isdigit())
    if field in _COUNTS or field.startswith('Num'):
        return categorical([value], [1])
    if (field in _FRACTIONS or field.lower().endswith('chance')
            or (path in ('params.threshold', 'params.heal', 'params.damage') and value <= 1)):
        return beta(value)
    if field == 'effect_seconds':
        return uniform(value, value)
    return lognormal(value)


def _numeric(tree, prefix):
    if isinstance(tree, dict):
        for key, value in tree.items():
            yield from _numeric(value, f'{prefix}.{key}')
    elif isinstance(tree, (list, tuple)):
        for i, value in enumerate(tree):
            yield from _numeric(value, f'{prefix}.{i}')
    elif type(tree) in (int, float):
        yield prefix, _prior(prefix, tree)


def _module(row):
    return importlib.import_module(f"env.combat.champions.{row['module']}")


def catalog(owners=None):
    """Full numeric inventory. Source coefficients retain zero spread."""
    from env.combat.engine import CHAMPIONS
    result = {}
    for cid, row in CHAMPIONS.items():
        if owners is not None and cid not in owners:
            continue
        module = _module(row)
        fields = timing_priors(cid, module.PLAN)
        for key in ('wave_seconds_per_hex', 'revive_retarget_seconds'):
            if key in module.PLAN:
                fields[key] = lognormal(module.PLAN[key])
        fields.update(_numeric({**row['base_stats'], **module.BASE_STATS_OVERRIDES}, 'stats'))
        fields.update(_numeric(getattr(module, 'BASE_STATS_BY_STAR', {}), 'by_star'))
        fields.update(_numeric(module.SOURCE_VARIABLES, 'source'))
        for key in ('cast', 'passive'):
            fields.update(_numeric(module.PLAN.get(key), key))
        fields.update(_numeric(module.PLAN.get('passive_params'), 'passive'))
        result[cid] = fields
    for cid, row in augments.CATALOG.items():
        if owners is not None and cid not in owners:
            continue
        rule = row.get('rule')
        if not rule:
            continue
        fields = dict(_numeric(rule['params'], 'params'))
        if rule['kind'] == 'hero':
            profile = heroes.PROFILES[rule['params']['mode']]
            fields.update(_numeric(heroes.ability(profile), 'ability'))
            fields.update(_numeric(profile['base_stats'], 'stats'))
        result[cid] = fields
    return result


def _assign(tree, path, value):
    key, *tail = path
    if isinstance(tree, list):
        key = int(key)
    if tail:
        _assign(tree[key], tail, value)
    else:
        tree[key] = value


def _validate(field, spec, default):
    values = support(spec)
    if field == 'target_tie':
        if spec['kind'] != 'categorical' or any(x not in ('seeded', 'stable') for x in spec['values']):
            raise ValueError('Expected seeded or stable target ties')
        return
    if spec['kind'] not in (default['kind'], 'categorical'):
        raise ValueError(f"{field} expects {default['kind']} or a weighted grid")
    if spec['kind'] == 'categorical':
        values = spec['values']
    if any(type(x) not in (float, int) or x < 0 or
           (spec['kind'] != 'lognormal' and not math.isfinite(x)) for x in values):
        raise ValueError(f'Invalid parameter support for {field}')
    if default['kind'] == 'beta' and max(values) > 1:
        raise ValueError(f'{field} must be in [0, 1]')
    positive = ('step_seconds', 'stats.health', 'stats.attack_speed', 'cast_curve_exponent', 'params.every',
                'params.period', 'params.attacks', 'params.ticks', 'ability.hit_interval')
    if field in positive and min(values) <= 0 and not (spec['kind'] == 'lognormal' and spec['sigma']):
        raise ValueError(f'{field} must be positive')
    if default['kind'] == 'categorical':
        if any(type(x) is not int for x in values):
            raise ValueError(f'{field} requires integer outcomes')
    if field.startswith(('source.', 'by_star.', 'cast.', 'passive.')) and spec != default:
        raise ValueError(f'{field} is a pinned source coefficient')


def overrides(seed, priors):
    """Resolve sparse experiments independently of board ordering and gameplay RNG."""
    if not isinstance(priors, dict):
        raise ValueError('Expected priors keyed by champion or augment ID')
    defaults = catalog(priors)
    result = {}
    for cid, fields in priors.items():
        if cid not in defaults or not isinstance(fields, dict):
            raise ValueError(f'Invalid parameter owner {cid}')
        values = {}
        for field, spec in fields.items():
            if field not in defaults[cid]:
                raise ValueError(f'Unknown parameter {cid}.{field}')
            default = defaults[cid][field]
            if spec == default:
                support(spec)
                continue
            _validate(field, spec, default)
            rng = random.Random(f'parameter:{seed}:{cid}:{field}')
            value = draw(spec, rng)
            if field != 'target_tie' and not math.isfinite(value):
                raise ValueError(f'Nonfinite draw for {cid}.{field}')
            values[field] = value
        if 'attack_launch_fraction' in values or 'attack_unlock_fraction' in values:
            launch = fields.get('attack_launch_fraction', defaults[cid]['attack_launch_fraction'])
            unlock = fields.get('attack_unlock_fraction', defaults[cid]['attack_unlock_fraction'])
            if max(support(launch)) > min(support(unlock)):
                raise ValueError('Launch must precede unlock for all draws')
        if values:
            result[cid] = values
    return result


def apply_fields(tree, values, prefix):
    for field, value in values.items():
        if field.startswith(prefix + '.'):
            _assign(tree, field.split('.')[1:], value)


def sample(seed, units, custom=None):
    rng = random.Random(f'domain:{seed}')
    out = {'effect_seconds': {}, 'attack_launch_fraction': {}, 'cast_curve_exponent': {}}
    for cid, unit in sorted({u.cid: u for u in units}.items()):
        for key, spec in timing_priors(cid, unit.module.PLAN).items():
            if len(set(support(spec))) > 1:
                out[key][cid] = draw(spec, rng)
    out['target_tie_salt'] = rng.getrandbits(64)
    for cid, values in (custom or {}).items():
        for field, value in values.items():
            out.setdefault(field, {})[cid] = value
    return out


def target_key(sim, actor, unit):
    if not sim.domain_randomization or sim.domain.get('target_tie', {}).get(actor.cid) == 'stable':
        return unit.uid
    # Only the last tie changes. Hex, role and surface-distance priorities stay fixed.
    return hashlib.sha256(f"{sim.domain['target_tie_salt']}:{unit.uid}".encode()).digest()
