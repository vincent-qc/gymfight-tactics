"""Baron Nashor: editable initial combat hypothesis, not client-certified."""
from env.combat.behavior import cast_plan, attack_plan, distance
CHAMPION_ID = 'DA_BaronNashor19'
PLAN = {'cast': [{'kind': 'physical',
           'values': [550.0, 825.0, 2475.0],
           'targets': 'all',
           'radius': 1,
           'hits': 1,
           'scaling': 'ad_ratio',
           'enabled': True},
          {'kind': 'magic',
           'values': [650.0, 1000.0, 3000.0],
           'targets': 'all',
           'radius': 1,
           'hits': 1,
           'scaling': 'ap',
           'enabled': True},
          {'kind': 'physical',
           'values': [35.0, 55.0, 250.0],
           'targets': 'all',
           'radius': 1,
           'hits': 1,
           'scaling': 'ad_ratio',
           'enabled': True},
          {'kind': 'stun',
           'values': [1.0, 1.0, 1.0],
           'targets': 'area',
           'radius': 1,
           'scaling': 'flat',
           'origin': 'legacy_range_based',
           'enabled': True}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1.924,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'effect_seconds': 0.502,
 'mana_lock_seconds': 1.924,
 'source_cast_seconds': 1.924,
 'source_lock_seconds': 1.924,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'ADDamageBase': [550, 550, 825, 2475, 2475],
 'APDamage': [650, 650, 1000, 3000, 3000],
 'ADDamagePerSummonAttack': [35, 35, 55, 250, 250]}

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    attack_plan(sim, u, target, PLAN)

def on_cast(sim, u, target):
    victims=list(sim.enemies(u))
    for v in victims:
        _packet(sim,u,v,0,1/max(1,len(victims)));_packet(sim,u,v,1,1/max(1,len(victims)));sim.cc(v,'stun',1)
    for _ in range(9):
        before=len(sim.units);sim.summon(u,'orchestra' if _<8 else 'riff_herald',ad=[35,55,250][u.star-1]*u.stat('ad')/max(1,u.base_ad))
        if len(sim.units)>before:sim.units[-1].kernel_state['attack_limit']=4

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
