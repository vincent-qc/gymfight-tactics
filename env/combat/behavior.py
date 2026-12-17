"""Shared champion operations. Champion-specific behavior belongs in champions/."""
from env.combat.engine import distance
from copy import deepcopy

def ability_ad_multiplier(unit):
    """Set 19 scaleAD starts at 100% at each star, independent of auto damage."""
    return unit.stat('ad') / unit.base_ad if unit.base_ad else 0.


def value(unit, op):
    if 'terms' in op:
        total = sum(value(unit, term) for term in op['terms'])
        if 'percent_of_total' in op:
            total *= op['percent_of_total'][unit.star - 1] / 100
        return total
    n = op['values'][unit.star - 1]
    scaling = op['scaling']
    if scaling == 'ap':
        return n * unit.stat('ap') / 100
    if scaling == 'ad_ratio':
        return n * ability_ad_multiplier(unit)
    if scaling == 'ad_percent':
        return n * unit.stat('ad') / 100
    if scaling in ('armor_percent', 'mr_percent'):
        return n * unit.stat(scaling.split('_')[0]) / 100
    if scaling == 'hp_percent':
        return n * unit.stat('max_hp') / 100
    if scaling == 'max_hp_ratio':
        return n * unit.stat('max_hp') / max(1, unit.base_hp)
    if scaling == 'missing_hp_percent':
        return n * max(0, unit.stat('max_hp') - unit.hp) / 100
    if scaling == 'flat':
        return n
    raise ValueError('Unknown scaling policy: ' + scaling)

def targets(sim, u, target, op):
    kind = op.get('targets', 'target')
    if kind == 'self':
        return [u]
    if kind == 'allies':
        return sorted(sim.allies(u), key=lambda v: v.hp / max(1, v.stat('max_hp')))[:op.get('count', 2)]
    if kind == 'all':
        return sim.enemies(u)
    if kind == 'nearest':
        return sim.nearest(u)[:op.get('count', 3)]
    if kind == 'area':
        origin = op['origin']
        if origin not in ('caster', 'target', 'legacy_range_based'):
            raise ValueError('Unknown area origin: ' + origin)
        center = u.pos if origin == 'caster' else target.pos if origin == 'target' and target else u.pos if u.stat('range') <= 2 else target.pos if target else u.pos
        return [v for v in sim.enemies(u) if distance(v.pos, center) <= op.get('radius', 1)]
    if target and target.alive:
        return [target]
    return sim.nearest(u)[:1]

def cast_plan(sim, u, target, plan):
    for index, op in enumerate(plan['cast']):
        if not op['enabled']:
            continue
        with sim.rule(f'champions.{u.cid}.cast.{index}'):
            selected = targets(sim, u, target, op)
            n = value(u, op)
            kind = op['kind']
            sim.emit('rule_evaluation', u, target, operation=index, parameters=deepcopy(op), resolved_value=n, ap=u.stat('ap'), ad=u.stat('ad'), base_ad=u.base_ad)
            for v in selected:
                if kind in ('physical', 'magic', 'true'):
                    for _ in range(u.champion_state.get(op['hits_counter'], op.get('hits_default', 1)) if 'hits_counter' in op else op.get('hits', 1)):
                        sim.damage(u, v, n, kind)
                elif kind == 'heal':
                    sim.heal(v, n, u)
                elif kind == 'shield':
                    sim.shield(v, n, op.get('duration', 4))
                elif kind == 'grow':
                    sim.buff(v, 'max_hp', n)
                    sim.heal(v, n, u)
                elif kind == 'buff':
                    sim.buff(v, op['stat'], n, op.get('duration'))
                elif kind == 'stun':
                    sim.cc(v, 'stun', min(n, 3))
                elif kind == 'burn':
                    sim.cc(v, 'wound', op['duration'])
                    sim.dot(u, v, n * v.stat('max_hp') * op['duration'], op['duration'], 'true')

def attack_plan(sim, u, target, plan):
    with sim.rule(f'champions.{u.cid}.passive'):
        p = plan.get('passive')
        if p and p['enabled'] and u.attacks % p.get('every', 1) == 0:
            n = value(u, p)
            if p['kind'] == 'heal':
                sim.heal(u, n)
            elif p['kind'] == 'poison':
                sim.dot(u, target, n, 15)
            else:
                sim.damage(u, target, n, p['kind'], label='passive')
