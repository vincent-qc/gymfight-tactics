"""JSON-compatible priors. Draw once per combat, never per event."""
import math
import random


def uniform(low, high):
    return dict(kind='uniform', low=low, high=high)


def beta(mean, std=0., *, low=0., high=1., p0=0., p1=0.):
    """Mean and std of the scaled Beta component, before optional endpoint weights."""
    return dict(kind='beta', mean=mean, std=std, low=low, high=high, p0=p0, p1=p1)


def lognormal(median, sigma=0.):
    """Positive duration or multiplier, with sigma in log space."""
    return dict(kind='lognormal', median=median, sigma=sigma)


def categorical(values, weights):
    return dict(kind='categorical', values=list(values), weights=list(weights))


def _number(x):
    return type(x) in (int, float) and math.isfinite(x)


def support(spec):
    """Validate a prior and return its attainable bounds or discrete values."""
    if not isinstance(spec, dict):
        raise ValueError('Expected a distribution mapping')
    kind = spec.get('kind')
    if kind == 'categorical' and set(spec) == {'kind', 'values', 'weights'}:
        xs, ws = spec['values'], spec['weights']
        if (isinstance(xs, list) and isinstance(ws, list) and xs and len(xs) == len(ws)
                and all(_number(w) and w >= 0 for w in ws) and 0 < sum(ws) < math.inf):
            return [x for x, w in zip(xs, ws) if w]
    elif all(_number(v) for k, v in spec.items() if k != 'kind'):
        if kind == 'uniform' and set(spec) == {'kind', 'low', 'high'} and spec['low'] <= spec['high']:
            return [spec['low'], spec['high']]
        if kind == 'beta' and set(spec) == {'kind', 'mean', 'std', 'low', 'high', 'p0', 'p1'}:
            lo, hi, m, sd = spec['low'], spec['high'], spec['mean'], spec['std']
            a, b = spec['p0'], spec['p1']
            if (0 <= lo < hi <= 1 and lo <= m <= hi and min(a, b, sd) >= 0 and a + b <= 1
                    and (sd == 0 or sd < math.sqrt((m - lo) * (hi - m)))):
                if a == 1 or b == 1:
                    return [lo if a == 1 else hi]
                return [lo if sd or a else m, hi if sd or b else m]
        if (kind == 'lognormal' and set(spec) == {'kind', 'median', 'sigma'}
                and spec['sigma'] >= 0 and spec['median'] >= 0):
            if not spec['sigma']:
                return [spec['median']]
            if spec['median'] > 0:
                return [0., math.inf]
    raise ValueError(f'Invalid distribution: {spec!r}')


def draw(spec, rng):
    values = support(spec)
    if all(x == values[0] for x in values):
        return values[0]
    kind = spec['kind']
    if kind == 'uniform':
        return rng.uniform(spec['low'], spec['high'])
    if kind == 'categorical':
        return rng.choices(spec['values'], weights=spec['weights'])[0]
    if kind == 'lognormal':
        return rng.lognormvariate(math.log(spec['median']), spec['sigma'])
    lo, hi = spec['low'], spec['high']
    if spec['p0'] or spec['p1']:
        u = rng.random()
        if u < spec['p0']:
            return lo
        if u < spec['p0'] + spec['p1']:
            return hi
    if not spec['std']:
        return spec['mean']
    mean = (spec['mean'] - lo) / (hi - lo)
    std = spec['std'] / (hi - lo)
    concentration = mean * (1 - mean) / (std * std) - 1
    # Beta(1, 1) preserves the historical uniform random stream.
    if math.isclose(mean, .5, rel_tol=1e-14) and math.isclose(concentration, 2., rel_tol=1e-14):
        return rng.uniform(lo, hi)
    return lo + (hi - lo) * rng.betavariate(mean * concentration, (1 - mean) * concentration)


def particles(prior, count, seed=0):
    """Approximate a continuous prior on a reproducible, reweightable grid."""
    if type(count) is not int or count < 1:
        raise ValueError('Expected a positive particle count')
    rng = random.Random(seed)
    return categorical([draw(prior, rng) for _ in range(count)], [1 / count] * count)


def update(prior, likelihoods):
    """Reweight a finite hypothesis grid with one independent observation."""
    support(prior)
    if prior['kind'] != 'categorical':
        raise ValueError('Use a finite grid for likelihood updates')
    if len(likelihoods) != len(prior['weights']) or not all(_number(x) and x >= 0 for x in likelihoods):
        raise ValueError('Need one nonnegative likelihood per hypothesis')
    weights = [w * p for w, p in zip(prior['weights'], likelihoods)]
    total = sum(weights)
    if not 0 < total < math.inf:
        raise ValueError('Observation has no finite positive support')
    return categorical(prior['values'], [w / total for w in weights])
