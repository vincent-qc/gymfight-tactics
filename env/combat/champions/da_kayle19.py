"""Kayle: editable initial combat hypothesis, not client-certified."""
from env.combat.behavior import cast_plan, attack_plan, distance
CHAMPION_ID = 'DA_Kayle19'
PLAN = {'cast': [{'kind': 'magic',
           'values': [180.0, 270.0, 2000.0],
           'targets': 'area',
           'radius': 2,
           'hits': 1,
           'scaling': 'ap',
           'origin': 'legacy_range_based',
           'enabled': True},
          {'kind': 'magic',
           'values': [45.0, 68.0, 480.0],
           'targets': 'target',
           'radius': 1,
           'hits': 1,
           'scaling': 'ap',
           'enabled': True}],
 'passive': {'every': 1,
             'kind': 'magic',
             'values': [45, 67, 500],
             'scaling': 'ap',
             'enabled': True},
 'passive_only': False,
 'cast_seconds': 0.493,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'effect_seconds': 0.132,
 'mana_lock_seconds': 4,
 'source_cast_seconds': 0.493,
 'source_lock_seconds': 4,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'APDamage': [45, 45, 67, 500, 500],
 'AOEDamageAP': [180, 180, 270, 2000, 2000],
 'SwordAPDamage': [45, 45, 68, 480, 480]}

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    attack_plan(sim,u,target,PLAN)
    if sim.t<u.champion_state.get('sword_window_until',0):u.champion_state['swords']=u.champion_state.get('swords',0)+1

def on_cast(sim, u, target):
    u.champion_state['sword_window_until']=sim.t+4.5;u.champion_state['swords']=0
    sim.buff(u,'as',u.base_as*.8,4.5);sim.buff(u,'range',99,4.5)
    def rain():
        if not u.alive:return
        victims=[v for v in sim.enemies(u) if distance(v.pos,target.pos)<=2]
        for v in victims:_packet(sim,u,v,0)
        if target.alive:_packet(sim,u,target,1,u.champion_state.get('swords',0))
    sim.later(4.5,rain)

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
