"""Akali: editable initial combat hypothesis, not client-certified."""
from env.combat.behavior import cast_plan, attack_plan, distance
CHAMPION_ID = 'DA_AkaliKDA19'
PLAN = {'cast': [{'kind': 'physical',
           'values': [80.0, 120.0, 5999.0],
           'targets': 'target',
           'radius': 1,
           'hits': 1,
           'scaling': 'ad_ratio',
           'terms': [{'values': [70, 105, 5000], 'scaling': 'ad_ratio'},
                     {'values': [10, 15, 999], 'scaling': 'ap'}],
           'enabled': True},
          {'kind': 'physical',
           'values': [260.0, 390.0, 19496.75],
           'targets': 'area',
           'radius': 1,
           'hits': 1,
           'scaling': 'ad_ratio',
           'origin': 'legacy_range_based',
           'enabled': True,
           'terms': [{'values': [70, 105, 5000], 'scaling': 'ad_ratio'},
                     {'values': [10, 15, 999], 'scaling': 'ap'}],
           'percent_of_total': [325, 325, 325],
           'source_calculation': 'Ignite Damage'}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1.017,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'effect_seconds': 0.369,
 'mana_lock_seconds': 1.017,
 'source_cast_seconds': 1.017,
 'source_lock_seconds': 1.017,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'ADDamage': [70, 70, 105, 5000, 5000], 'APDamage': [10, 10, 15, 999, 999]}

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    attack_plan(sim, u, target, PLAN)

def on_cast(sim, u, target):
    from env.lib.hex import cube, from_cube
    paint=u.champion_state.setdefault('painted_units',[])
    ground=u.champion_state.setdefault('painted_hexes',[])
    enemies=sim.enemies(u)
    if not enemies:return
    start=cube(u.pos)
    best=[];best_hexes=[]
    for endpoint in enemies:
        end=cube(endpoint.pos);steps=max(1,distance(u.pos,endpoint.pos));hexes=[]
        for i in range(steps+1):
            f=i/steps;point=[start[k]+(end[k]-start[k])*f for k in range(3)];rounded=list(map(round,point))
            k=max(range(3),key=lambda k:abs(rounded[k]-point[k]));rounded[k]=-sum(rounded[j] for j in range(3) if j!=k)
            hexes.append(list(from_cube(rounded)))
        selected=[v for v in enemies if list(v.pos) in hexes]
        if sum(v.uid not in paint for v in selected)>sum(v.uid not in paint for v in best) or not best:best=selected;best_hexes=hexes
    for pos in best_hexes:
        if pos not in ground:ground.append(pos)
    for v in best:
        if v.uid not in paint:paint.append(v.uid)
        _packet(sim,u,v,0);sim.cc(v,'vulnerable',10**6,magnitude=.08)
    if u.casts%3==0:
        for v in enemies:
            if v.uid in paint or list(v.pos) in ground:_packet(sim,u,v,1)

def on_tick(sim, u, dt):
    for v in sim.enemies(u):
        if list(v.pos) in u.champion_state.get('painted_hexes',[]):sim.cc(v,'vulnerable',1,magnitude=.08)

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
