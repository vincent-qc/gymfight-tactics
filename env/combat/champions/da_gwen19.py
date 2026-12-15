"""Gwen: editable initial combat hypothesis, not client-certified."""
from env.combat.behavior import cast_plan, attack_plan, distance
CHAMPION_ID = 'DA_Gwen19'
PLAN = {'cast': [{'kind': 'magic',
           'values': [90.0, 135.0, 4000.0],
           'targets': 'area',
           'radius': 1,
           'hits': 1,
           'scaling': 'ap',
           'origin': 'legacy_range_based',
           'enabled': True},
          {'kind': 'magic',
           'values': [870.0, 1375.0, 8000.0],
           'targets': 'target',
           'radius': 1,
           'hits': 1,
           'scaling': 'ap',
           'enabled': True}],
 'passive': {'every': 1,
             'kind': 'magic',
             'values': [60, 90, 1000],
             'scaling': 'ap',
             'enabled': True},
 'passive_only': False,
 'cast_seconds': 2.644,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'effect_seconds': 1.484,
 'mana_lock_seconds': 2.644,
 'source_cast_seconds': 2.644,
 'source_lock_seconds': 2.644,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'RefundManaAmount': [50, 50, 50, 200, 200],
 'BonusAutoDamageAP': [60, 60, 90, 1000, 1000],
 'BonusConeDamageAP': [22, 22, 35, 500, 500],
 'RowDamageAP': [90, 90, 135, 4000, 4000],
 'SplitDamageAP': [870, 870, 1375, 8000, 8000]}

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    sim.damage(u,target,[60,90,1000][u.star-1]*u.stat('ap')/100,'magic',label='passive')
    for v in sim.enemies(u):
        if v is not target and distance(v.pos,target.pos)<=1:sim.damage(u,v,[22,35,500][u.star-1]*u.stat('ap')/100,'magic',label='passive')

def on_cast(sim, u, target):
    victims=[v for v in sim.enemies(u) if distance(v.pos,target.pos)<=1]
    for v in victims:_packet(sim,u,v,0);_packet(sim,u,v,1,1/max(1,len(victims)))
    if len(victims)<=1:u.mana=min(u.stat('max_mana'),u.mana+50)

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
