"""Kayn: editable initial combat hypothesis, not client-certified."""
from env.combat.behavior import cast_plan, attack_plan, distance
CHAMPION_ID = 'DA_Kayn19'
PLAN = {'cast': [{'kind': 'physical',
           'values': [120.0, 185.0, 285.0],
           'targets': 'target',
           'radius': 2,
           'hits': 1,
           'scaling': 'ad_ratio',
           'enabled': True}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.73,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'effect_seconds': 0.459,
 'mana_lock_seconds': 0.73,
 'source_cast_seconds': 0.73,
 'source_lock_seconds': 0.73,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'SpellPhysicalDamage': [105, 105, 160, 240, 240], 'SpellMagicDamage': [15, 15, 25, 45, 45]}

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    if u.champion_state.get('shadow_assassin'):
        sim.damage(u,target,u.stat('ad')*.35,'magic',label='passive')

def on_cast(sim, u, target):
    cast_plan(sim,u,target,PLAN)
    if u.champion_state.get('shadow_assassin'):
        from env.combat.behavior import value
        sim.damage(u,target,value(u,PLAN['cast'][0])*.35,'magic')

def on_tick(sim, u, dt):
    if _upgraded(u) and not u.champion_state.get('shadow_assassin') and u.hp/u.stat('max_hp')<=.7:
        u.champion_state['shadow_assassin']=True;sim.cc(u,'untargetable',.5)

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
