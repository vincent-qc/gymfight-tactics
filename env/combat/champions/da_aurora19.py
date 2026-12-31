"""Aurora: editable initial combat hypothesis, not client-certified."""
from env.combat.behavior import cast_plan, attack_plan, distance
from env.combat.projectiles import ray_hits, relocate
CHAMPION_ID = 'DA_Aurora19'
PLAN = {'cast': [{'kind': 'magic',
           'values': [320.0, 480.0, 2000.0],
           'targets': 'all',
           'radius': 2,
           'hits': 1,
           'scaling': 'ap',
           'enabled': True},
          {'kind': 'magic',
           'values': [95.0, 145.0, 1500.0],
           'targets': 'all',
           'radius': 1,
           'hits': 1,
           'scaling': 'ap',
           'enabled': True}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.516,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'effect_seconds': 0.019,
 'mana_lock_seconds': 0.516,
 'source_cast_seconds': 0.516,
 'source_lock_seconds': 0.516,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'PrimaryDamageAP': [320, 320, 480, 2000, 2000], 'AOEDamageAP': [95, 95, 145, 1500, 1500]}

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    attack_plan(sim, u, target, PLAN)

def on_cast(sim, u, target):
    enemies = sim.nearest(u)
    if not enemies:
        return
    start = u.pos
    occupied = {v.pos for v in sim.units if v.alive}
    # Try free backsteps and fire through the most enemies. Prefer the
    # incumbent target on ties. Riot caps the leap at four hexes. Beam width remains estimated.
    origins = [p for p in ((r,c) for r in range(8) for c in range(7))
               if p not in occupied and distance(start,p) <= 4
               and distance(p, target.pos) >= distance(start, target.pos)]
    if u.status.get('root', 0) > sim.t or not origins:
        origins = [start]
    options = ((p, ray_hits(sim, u, p, v.pos, width=.35)) for p in origins for v in enemies)
    origin, victims = max(options, key=lambda row: (len(row[1]), target in row[1],
                                                    distance(row[0], target.pos)))
    relocate(sim, u, origin, 'aurora_blink')
    strongest = sorted(victims, key=lambda v: (-v.hp, v.uid))[:2]
    for victim in victims:
        _packet(sim, u, victim, 0 if victim in strongest else 1)
    relocate(sim, u, start, 'aurora_return')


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

def _upgraded(u):
    return bool(u.champion_state.get('heartsteel_upgraded', False))

def _active(sim, u, trait):
    return trait in getattr(sim, 'active_traits', [{}, {}])[u.team]
