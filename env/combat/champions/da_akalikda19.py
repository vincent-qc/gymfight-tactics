"""Akali: editable initial combat hypothesis, not client-certified."""
from env.combat.champions import modify_incoming_damage, on_death, on_kill
from env.combat.behavior import attack_plan
from env.lib.hex import hex_line
CHAMPION_ID = 'DA_AkaliKDA19'
PAINT_VULNERABILITY = .10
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
    paint=u.champion_state.setdefault('painted_units',[])
    ground=u.champion_state.setdefault('painted_hexes',[])
    enemies=sim.enemies(u)
    if not enemies:return
    best=[];best_hexes=[]
    for endpoint in enemies:
        hexes = [list(p) for p in hex_line(u.team, u.pos, endpoint.pos)]
        selected=[v for v in enemies if list(v.pos) in hexes]
        if sum(v.uid not in paint for v in selected)>sum(v.uid not in paint for v in best) or not best:best=selected;best_hexes=hexes
    for pos in best_hexes:
        if pos not in ground:ground.append(pos)
    for v in best:
        if v.uid not in paint:paint.append(v.uid)
        _packet(sim,u,v,0);sim.cc(v,'vulnerable',10**6,magnitude=PAINT_VULNERABILITY)
    if u.casts%3==0:
        for v in enemies:
            if v.uid in paint or list(v.pos) in ground:_packet(sim,u,v,1)

def on_tick(sim, u, dt):
    for v in sim.enemies(u):
        if list(v.pos) in u.champion_state.get('painted_hexes',[]):sim.cc(v,'vulnerable',1,magnitude=PAINT_VULNERABILITY)


BASE_STATS_OVERRIDES = {}

def _packet(sim, u, target, index, multiplier=1):
    from env.combat.behavior import value
    op = PLAN['cast'][index]
    n = value(u, op) * multiplier
    if op['kind'] == 'heal': return sim.heal(target, n, u)
    if op['kind'] == 'shield': return sim.shield(target, n, op.get('duration', 4))
    return sim.damage(u, target, n, op['kind'])
