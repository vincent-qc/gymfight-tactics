"""Illaoi: editable initial combat hypothesis, not client-certified."""
from env.combat.behavior import cast_plan, attack_plan, distance
from env.combat.projectiles import ray_hits
CHAMPION_ID = 'DA_Illaoi19'
PLAN = {'cast': [{'kind': 'heal',
           'values': [300.0, 350.0, 550.0],
           'targets': 'self',
           'duration': 4,
           'scaling': 'ap',
           'enabled': True},
          {'kind': 'magic',
           'values': [120.0, 180.0, 270.0],
           'targets': 'target',
           'radius': 2,
           'hits': 1,
           'scaling': 'ap',
           'enabled': True}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1.153,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'effect_seconds': 0.769,
 'mana_lock_seconds': 1.153,
 'source_cast_seconds': 1.153,
 'source_lock_seconds': 1.153,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'APHeal': [300, 300, 350, 550, 550], 'APDamage': [120, 120, 180, 270, 270]}

def on_start(sim, u):
    if u.champion_state.get('fame',0)>=175:
        u.champion_state['platinum']=True;sim.buff(u,'durability',.15)

def on_attack(sim, u, target):
    attack_plan(sim, u, target, PLAN)

def on_cast(sim, u, target):
    _packet(sim, u, u, 0)
    for v in ray_hits(sim, u, u.pos, target.pos, length=2, width=.25):
        _packet(sim, u, v, 1)
    if u.champion_state.get('platinum'):u.champion_state['gold_generated']=u.champion_state.get('gold_generated',0)+1
    else:
        gold=u.champion_state.get('gold',0);u.champion_state['fame']=u.champion_state.get('fame',0)+3+int(min(70,gold)//10)
        if u.champion_state['fame']>=175:u.champion_state['platinum']=True;sim.buff(u,'durability',.15)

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
