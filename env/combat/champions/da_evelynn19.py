"""Evelynn: editable initial combat hypothesis, not client-certified."""
from env.combat.behavior import cast_plan, attack_plan, distance
CHAMPION_ID = 'DA_Evelynn19'
PLAN = {'cast': [{'kind': 'magic',
           'values': [230.0, 345.0, 550.0],
           'targets': 'target',
           'radius': 2,
           'hits': 1,
           'scaling': 'ap',
           'enabled': True},
          {'kind': 'magic',
           'values': [90.0, 135.0, 215.0],
           'targets': 'target',
           'radius': 1,
           'hits': 1,
           'scaling': 'ap',
           'enabled': True}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.599,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'effect_seconds': 0.18,
 'mana_lock_seconds': 0.599,
 'source_cast_seconds': 0.599,
 'source_lock_seconds': 0.599,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'DamageTarget': [230, 230, 345, 550, 550], 'DamageNonTarget': [90, 90, 135, 215, 215]}

def on_start(sim, u):
    from env.combat.engine import neighbors
    victims=sim.nearest(u)
    if victims:
        target=victims[0];occupied={v.pos for v in sim.units if v.alive}
        spots=[p for p in neighbors(target.pos) if p not in occupied]
        if spots:u.pos=max(spots,key=lambda p:((p[0] if u.team==0 else -p[0]),distance(p,u.pos)))
    u.champion_state['enshroud_until']=sim.t+15;sim.cc(u,'attack_untargetable',15)

def on_attack(sim, u, target):
    attack_plan(sim, u, target, PLAN)

def on_cast(sim, u, target):
    from env.combat.behavior import value
    sim.damage(u,target,value(u,PLAN['cast'][0]),'magic',resist_ignore=.35)
    for v in sim.enemies(u):
        if v is not target and distance(v.pos,target.pos)<=1:sim.damage(u,v,value(u,PLAN['cast'][1]),'magic',resist_ignore=.35)

def on_tick(sim, u, dt):
    active=sim.t<u.champion_state.get('enshroud_until',0) and len(sim.allies(u))>=4
    previous=u.champion_state.get('enshroud_durability',False)
    if active!=previous:sim.buff(u,'durability',.5 if active else -.5);u.champion_state['enshroud_durability']=active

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
