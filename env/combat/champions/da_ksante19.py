"""K'Sante: editable initial combat hypothesis, not client-certified."""
from env.combat.behavior import cast_plan, attack_plan, distance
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
           'terms': [{'values': [50.0, 75.0, 120.0], 'scaling': 'flat'},
                     {'values': [50.0, 75.0, 120.0], 'scaling': 'flat'}],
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

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    if _upgraded(u):_packet(sim,u,target,2)

def on_cast(sim, u, target):
    _packet(sim,u,u,0)
    _packet(sim,u,target,1);sim.cc(target,'stun',1.25)
    for v in sim.enemies(u):
        if distance(v.pos,u.pos)<=1:v.target=u.uid;sim.cc(v,'taunted',1.25)
    if _upgraded(u) and not u.champion_state.get('heartsteel_defenses'):
        u.champion_state['heartsteel_defenses']=True;sim.buff(u,'armor',25);sim.buff(u,'mr',25)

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
