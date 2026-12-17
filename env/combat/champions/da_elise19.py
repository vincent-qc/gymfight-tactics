"""Elise: sourced damage-leader aim and first-hit Cocoon; geometry estimated."""
from env.combat.behavior import cast_plan, attack_plan, distance
CHAMPION_ID = 'DA_Elise19'
PLAN = {'cast': [{'kind': 'heal',
           'values': [280.0, 330.0, 400.0],
           'targets': 'self',
           'duration': 4,
           'scaling': 'ap',
           'enabled': True},
          {'kind': 'magic',
           'values': [90.0, 135.0, 200.0],
           'targets': 'target',
           'radius': 2,
           'hits': 1,
           'scaling': 'ap',
           'enabled': True},
          {'kind': 'heal',
           'values': [230.0, 300.0, 350.0],
           'targets': 'self',
           'duration': 4,
           'scaling': 'ap',
           'enabled': True},
          {'kind': 'stun',
           'values': [1.5, 1.5, 1.5],
           'targets': 'area',
           'radius': 1,
           'scaling': 'flat',
           'origin': 'legacy_range_based',
           'enabled': True}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.929,
 'estimate': True,
 'limitations': ['Cocoon first-hit interception is sourced; circular unit radii and 0.25-hex '
                 'missile radius are estimates. Flight remains immediate at the existing effect time.'],
 'projectile_radius_hex': 0.25,
 'mana_lock_seconds': 0.929,
 'source_cast_seconds': 0.929,
 'source_lock_seconds': 0.929,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'BonusHealth': [280, 280, 330, 400, 400],
 'Damage': [90, 90, 135, 200, 200],
 'HealAmount': [230, 230, 300, 350, 350]}

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    attack_plan(sim, u, target, PLAN)

def on_cast(sim, u, target):
    if not u.champion_state.get('spider_form'):
        from env.combat.behavior import value
        gain=value(u,PLAN['cast'][0]);sim.buff(u,'max_hp',gain);sim.heal(u,gain,u);u.champion_state['spider_form']=True
    else:_packet(sim,u,u,2)
    aimed=max(sim.enemies(u),key=lambda x:(x.damage,x.uid),default=None)
    if aimed is None:return
    from env.combat.projectiles import segment_hits
    hits=segment_hits(sim,u,aimed.pos,PLAN['projectile_radius_hex'])
    if not hits:return
    victim=hits[0]
    sim.emit('projectile_collision',u,victim,aimed_target=aimed.uid,
             projectile='elise_cocoon',approximate_geometry=True)
    _packet(sim,u,victim,1)
    sim.cc(victim,'stun',1.5)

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
