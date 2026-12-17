"""Alune: editable initial combat hypothesis, not client-certified."""
from env.combat.behavior import cast_plan, attack_plan, distance
from env.combat.trait.da_heartsteel19 import upgraded
CHAMPION_ID = 'DA_Alune19'
PLAN = {'cast': [{'kind': 'magic',
           'values': [315.0, 475.0, 2250.0],
           'targets': 'area',
           'radius': 2,
           'hits': 1,
           'scaling': 'ap',
           'origin': 'legacy_range_based',
           'enabled': True},
          {'kind': 'magic',
           'values': [340.0, 510.0, 2750.0],
           'targets': 'target',
           'radius': 2,
           'hits': 1,
           'scaling': 'ap',
           'enabled': True},
          {'kind': 'magic',
           'values': [35.0, 52.0, 72.0],
           'targets': 'target',
           'radius': 2,
           'hits': 1,
           'scaling': 'ap',
           'enabled': True}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1.295,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'effect_seconds': 0.962,
 'mana_lock_seconds': 1.295,
 'source_cast_seconds': 1.295,
 'source_lock_seconds': 1.295,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'Damage': [315, 315, 475, 2250, 2250],
 'AOESplitDamage': [340, 340, 510, 2750, 2750],
 'HeartsteelStanAPDamage': [35, 35, 52, 72, 72]}

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    attack_plan(sim, u, target, PLAN)

def on_cast(sim, u, target):
    center = target.pos

    def hit(v, index, share=1.):
        if not v.alive:
            return
        dealt = _packet(sim, u, v, index, share)
        excess = v.kernel_state.get('fatal_overkill', 0)
        if v is not target or v.alive or excess <= 0:
            return
        # Reuse the unspent fraction of the raw hit. Each new victim then
        # applies its own defenses, without amplifying the first hit twice.
        recipients = sorted(sim.nearest(u), key=lambda other: (distance(center, other.pos), other.uid))[:2]
        for other in recipients:
            _packet(sim, u, other, index, share * excess / (dealt + excess) / len(recipients))

    hit(target, 0)
    near = [v for v in sim.nearest(u) if distance(v.pos, center) <= 2]
    for v in near:
        hit(v, 1, 1 / len(near))
    if upgraded(sim, u):
        for _ in range(5):
            hit(target, 2)


def on_tick(sim, u, dt):
    second = int(sim.t)
    if u.champion_state.get('last_second', -1) == second:
        return
    u.champion_state['last_second'] = second

def modify_incoming_damage(sim, u, amount):
    return amount

def on_death(sim, u):
    return False

def on_kill(sim, u, target):
    pass


BASE_STATS_OVERRIDES = {}

def _packet(sim, u, target, index, multiplier=1):
    from env.combat.behavior import value
    op = PLAN['cast'][index]
    n = value(u, op) * multiplier
    if op['kind'] == 'heal': return sim.heal(target, n, u)
    if op['kind'] == 'shield': return sim.shield(target, n, op.get('duration', 4))
    return sim.damage(u, target, n, op['kind'])

def _active(sim, u, trait):
    return trait in getattr(sim, 'active_traits', [{}, {}])[u.team]
