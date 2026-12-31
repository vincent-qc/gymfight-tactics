"""K'Sante: editable initial combat hypothesis, not client-certified."""
from env.combat.champions import modify_incoming_damage, on_death, on_kill
from env.combat.patch19_2 import apply_spell
from env.combat.behavior import distance
from env.combat.projectiles import dash_to_target, relocate, segment_hits
from env.lib.hex import cube, from_cube
from env.combat.trait.da_heartsteel19 import upgraded
CHAMPION_ID = 'DA_KSante19'
PLAN = {'cast': [{'kind': 'shield',
           'values': [550.0, 650.0, 800.0],
           'targets': 'self',
           'duration': 4,
           'scaling': 'ap',
           'enabled': True},
          {'kind': 'physical',
           'values': [150.0, 225.0, 360.0],
           'targets': 'target',
           'radius': 1,
           'hits': 1,
           'scaling': 'ad_ratio',
           'enabled': True},
          {'kind': 'physical',
           'values': [50.0, 75.0, 120.0],
           'targets': 'target',
           'radius': 2,
           'hits': 1,
           'scaling': 'ad_ratio',
           'enabled': True,
           'terms': [{'values': [50.0, 75.0, 120.0], 'scaling': 'armor_percent'},
                     {'values': [50.0, 75.0, 120.0], 'scaling': 'mr_percent'}],
           'source_calculation': 'ALL OUT Damage'},
          {'kind': 'stun',
           'values': [4.0, 4.0, 4.0],
           'targets': 'area',
           'radius': 1,
           'scaling': 'flat',
           'origin': 'legacy_range_based',
           'enabled': True}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.867,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'mana_lock_seconds': 4,
 'source_cast_seconds': 0.867,
 'source_lock_seconds': 4,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'APShield': [550, 550, 650, 800, 800],
 'ADDamage': [150, 150, 225, 360, 360],
 'HeartsteelStanArmorMRPercentDamageOnAttack': [50, 50, 75, 120, 120]}
apply_spell(CHAMPION_ID, SOURCE_VARIABLES, PLAN)

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)
    if upgraded(sim, u):
        sim.buff(u, 'armor', 25)
        sim.buff(u, 'mr', 25)


def on_attack(sim, u, target):
    if upgraded(sim, u):
        _packet(sim, u, target, 2)


def on_cast(sim, u, target):
    _packet(sim, u, u, 0)
    if not target.alive or target.status.get('untargetable', 0) > sim.t:
        target = next(iter(sim.nearest(u)), None)
    if not target:
        return
    # Estimate one hex of push along the charge. A blocker is hit, never
    # overwritten. The caster follows only after the target actually moves.
    line = segment_hits(sim, u, target.pos, .25)
    for enemy in line:
        if enemy is not target:
            sim.cc(enemy, 'stun', 1.25)
    dash_to_target(sim, u, target, 'ksante_charge')
    stunned = sim.cc(target, 'stun', 1.25)
    # Stun reactions may kill the target, cleanse the stun or grant immunity.
    if (stunned and target.alive and not sim.cc_immune(target)
            and target.status.get('stun', 0) > sim.t
            and distance(u.pos, target.pos) == 1 and u.status.get('root', 0) <= sim.t):
        old = target.pos
        dest = from_cube([2*b-a for a,b in zip(cube(u.pos), cube(old))])
        blocker = next((v for v in sim.enemies(u) if v.pos == dest), None)
        if blocker:
            sim.cc(blocker, 'stun', 1.25)
        elif relocate(sim, target, dest, 'ksante_push'):
            relocate(sim, u, old, 'ksante_follow')
    _packet(sim, u, target, 1)
    for v in sim.nearest(u, for_attack=True):
        if distance(v.pos, u.pos) <= 1 and sim.cc(v, 'taunted', 1.25):
            v.target = u.uid


def on_tick(sim, u, dt):
    second = int(sim.t)
    if u.champion_state.get('last_second', -1) == second:
        return
    u.champion_state['last_second'] = second


BASE_STATS_OVERRIDES = {}

def _packet(sim, u, target, index, multiplier=1):
    from env.combat.behavior import value
    op = PLAN['cast'][index]
    n = value(u, op) * multiplier
    if op['kind'] == 'heal': return sim.heal(target, n, u)
    if op['kind'] == 'shield': return sim.shield(target, n, op.get('duration', 4), spell=target is u)
    return sim.damage(u, target, n, op['kind'])
