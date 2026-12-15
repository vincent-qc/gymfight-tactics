"""Locke: editable initial combat hypothesis, not client-certified."""
from env.combat.behavior import cast_plan, attack_plan, distance
CHAMPION_ID = 'DA_Locke19'
PLAN = {'cast': [{'kind': 'magic',
           'values': [15.0, 22.0, 400.0],
           'targets': 'area',
           'radius': 1,
           'hits': 1,
           'scaling': 'ap',
           'origin': 'legacy_range_based',
           'enabled': True},
          {'kind': 'magic',
           'values': [125.0, 185.0, 2500.0],
           'targets': 'target',
           'radius': 1,
           'hits': 1,
           'scaling': 'ap',
           'enabled': True}],
 'passive': {'every': 1,
             'kind': 'magic',
             'values': [50, 75, 500],
             'scaling': 'ap',
             'enabled': True},
 'passive_only': False,
 'cast_seconds': 1.039,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'effect_seconds': 0.315,
 'mana_lock_seconds': 1.039,
 'source_cast_seconds': 1.039,
 'source_lock_seconds': 1.039,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'APDamageOnAttack': [50, 50, 75, 500, 500],
 'APDamageBase': [15, 15, 22, 400, 400],
 'FinalAPDamage': [125, 125, 185, 2500, 2500]}

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    marks=u.champion_state.get('marks',{}).get(target.uid,0)
    sim.damage(u,target,[50,75,500][u.star-1]*u.stat('ap')/100*(1+.15*marks),'magic',label='passive')

def on_cast(sim, u, target):
    victims=[v for v in sim.nearest(u,for_attack=True) if distance(u.pos,v.pos)<=4]
    if not victims:return
    v=max(victims,key=lambda v:(distance(u.pos,v.pos),v.uid));marks=u.champion_state.setdefault('marks',{})
    for nail in range(3):
        _packet(sim,u,v,0,1+.15*marks.get(v.uid,0));marks[v.uid]=marks.get(v.uid,0)+1
    _packet(sim,u,v,1,1+.15*marks.get(v.uid,0))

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


BASE_STATS_OVERRIDES = {"health": 1000}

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
