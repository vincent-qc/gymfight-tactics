"""Lucian: editable initial combat hypothesis, not client-certified."""
from env.combat.trait.da_encore19 import projectile_damage
from env.combat.behavior import cast_plan, attack_plan, distance
CHAMPION_ID = 'DA_Lucian19'
PLAN = {'cast': [{'kind': 'physical',
           'values': [90.0, 135.0, 205.0],
           'targets': 'target',
           'radius': 1,
           'hits': 2,
           'scaling': 'ad_ratio',
           'terms': [{'values': [90.0, 135.0, 205.0], 'scaling': 'ad_ratio'},
                     {'values': [8.0, 12.0, 18.0], 'scaling': 'ap'}],
           'enabled': True}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.93,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'mana_lock_seconds': 0.93,
 'source_cast_seconds': 0.93,
 'source_lock_seconds': 0.93,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'ADDamage': [90, 90, 135, 205, 205], 'APDamage': [8, 8, 12, 18, 18]}

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    attack_plan(sim, u, target, PLAN)

def on_cast(sim, u, target):
    # HC6-DASH: provisional four-hex lateral envelope from batch006.
    occupied={v.pos for v in sim.units if v.alive}
    enemies=sim.enemies(u)
    options=[]
    for row in range(8):
        for col in range(7):
            p=(row,col)
            if p in occupied or distance(u.pos,p)>4:continue
            if any(distance(p,v.pos)<=u.stat('range') for v in enemies):
                options.append(p)
    if options:
        previous=u.pos
        def priority(p):
            depth=p[0] if u.team==0 else 7-p[0]
            return depth,-abs(p[1]-previous[1]),distance(p,target.pos)
        u.pos=min(options,key=priority)
        sim.emit('move',u,position=list(u.pos),previous=list(previous),label='lucian_dash')
    if not u.traits_state.get('encore'):
        return cast_plan(sim, u, target, PLAN)
    with sim.rule(f'champions.{u.cid}.cast.0'):
        from env.combat.behavior import value
        op = PLAN['cast'][0]
        raw = value(u, op)
        for _ in range(op['hits']):
            projectile_damage(sim, u, target, raw, op['kind'])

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
