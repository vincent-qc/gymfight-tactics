"""Briar: editable initial combat hypothesis, not client-certified."""
from env.combat.patch19_2 import apply_spell
from env.combat.behavior import cast_plan, attack_plan, distance
from env.combat.projectiles import dash_to_target
CHAMPION_ID = 'DA_Briar19'
PLAN = {'cast': [{'kind': 'heal',
           'values': [80.0, 120.0, 160.0],
           'targets': 'self',
           'duration': 4,
           'scaling': 'ap',
           'enabled': True},
          {'kind': 'physical',
           'values': [95.0, 145.0, 230.0],
           'targets': 'target',
           'radius': 2,
           'hits': 1,
           'scaling': 'ad_ratio',
           'enabled': True},
          {'kind': 'physical',
           'values': [80.0, 120.0, 190.0],
           'targets': 'target',
           'radius': 1,
           'hits': 1,
           'scaling': 'ad_ratio',
           'enabled': True}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1.414,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'effect_seconds': 0.512,
 'mana_lock_seconds': 1.414,
 'source_cast_seconds': 1.414,
 'source_lock_seconds': 1.414,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'HealFrenzyAP': [80, 80, 120, 160, 160],
 'DamageAOEAD': [95, 95, 145, 230, 230],
 'DamageFrenzyAD': [80, 80, 120, 190, 190]}
apply_spell(CHAMPION_ID, SOURCE_VARIABLES, PLAN)

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    if u.champion_state.get('empowered_attacks',0)>0:
        for _ in range(1):_packet(sim,u,target,2)
        u.champion_state['empowered_attacks']-=1
        if u.champion_state['empowered_attacks']==0:
            u.champion_state['replace_basic_attack']=False;sim.buff(u,'as',-u.champion_state.pop('attack_window_as',0))

def on_cast(sim, u, target):
    _packet(sim,u,u,0)
    victims=[v for v in sim.nearest(u,for_attack=True) if distance(v.pos,u.pos)<=3]
    if victims:
        target=max(victims,key=lambda v:(distance(v.pos,u.pos),v.uid))
        dash_to_target(sim, u, target, 'briar_dash')
        u.target = target.uid
        for v in sim.enemies(u):
            if distance(v.pos,target.pos)<=1:_packet(sim,u,v,1)
    u.champion_state['empowered_attacks']=3;u.champion_state['replace_basic_attack']=True
    bonus=u.base_as*2
    sim.buff(u, 'as', bonus - u.champion_state.get('attack_window_as', 0))
    u.champion_state['attack_window_as'] = bonus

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
