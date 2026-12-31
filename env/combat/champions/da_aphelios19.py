"""Aphelios: editable initial combat hypothesis, not client-certified."""
from env.combat.patch19_2 import apply_spell
from env.combat.behavior import cast_plan, attack_plan, distance
import math
from env.combat.projectiles import ray_hits
from env.combat.trait.da_heartsteel19 import upgraded
CHAMPION_ID = 'DA_Aphelios19'
PLAN = {'cast': [{'kind': 'physical',
           'values': [375.0, 565.0, 3300.0],
           'targets': 'target',
           'radius': 2,
           'hits': 1,
           'scaling': 'ad_ratio',
           'terms': [{'values': [315, 475, 3000], 'scaling': 'ad_ratio'},
                     {'values': [60, 90, 300], 'scaling': 'ap'}],
           'enabled': True},
          {'kind': 'physical',
           'values': [56.25, 84.75, 3300.0],
           'targets': 'target',
           'radius': 1,
           'hits': 1,
           'scaling': 'ad_ratio',
           'enabled': True,
           'terms': [{'values': [315, 475, 3000], 'scaling': 'ad_ratio'},
                     {'values': [60, 90, 300], 'scaling': 'ap'}],
           'percent_of_total': [15, 15, 100],
           'source_calculation': 'Bolt Damage'}],
 'passive': {'every': 4,
             'kind': 'physical',
             'values': [9, 14, 200],
             'scaling': 'ad_ratio',
             'enabled': True},
 'passive_only': False,
 'cast_seconds': 3.2,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'effect_seconds': 2.102,
 'mana_lock_seconds': 4,
 'source_cast_seconds': 3.2,
 'source_lock_seconds': 4,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'MaxChakramsExtraAD': [30, 30, 30, 500, 500],
 'PercentSecondaryDamage': [15, 15, 15, 100, 100],
 'HeartsteelStanADDamage': [9, 9, 14, 200, 200],
 'ADDamage': [315, 315, 475, 3000, 3000],
 'APDamage': [60, 60, 90, 300, 300]}
apply_spell(CHAMPION_ID, SOURCE_VARIABLES, PLAN)

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:sim.buff(u,'mana_regen',2)
    u.champion_state['chakrams']=5 if upgraded(sim, u) else 0

def on_attack(sim, u, target):
    n=u.champion_state.get('chakrams',0)
    if n:sim.damage(u,target,[9,14,200][u.star-1]*u.stat('ad')/max(1,u.base_ad)*n,'physical',label='passive')
    if u.attacks%4==0:
        n=min(15,n+1);u.champion_state['chakrams']=n
        if n==15 and not u.champion_state.get('max_chakrams'):
            u.champion_state['max_chakrams']=True;sim.buff(u,'ad',u.base_ad*SOURCE_VARIABLES['MaxChakramsExtraAD'][u.star]/100);sim.buff(u,'range',99)

def on_cast(sim, u, target):
    impacts = [(v, v.pos) for v in sim.nearest(u)[:3]]
    for victim, _ in impacts:
        _packet(sim, u, victim, 0)
    # One 16-bolt fan shared over the impact points. Assume radial spacing
    # and resolve intersections at release. Exact paths and flight time unknown.
    for i, (_, origin) in enumerate(impacts):
        count = len(range(i, 16, len(impacts)))
        for j in range(count):
            angle = math.tau * j / count
            victims = ray_hits(sim, u, origin, u.pos, angle=angle + math.pi, width=.15)
            sim.emit('split_bolt', u, origin=list(origin), victims=[v.uid for v in victims],
                     approximate_geometry=True)
            for victim in victims:
                _packet(sim, u, victim, 1)
    sim.buff(u, 'as', u.base_as * .75, 4)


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

def _active(sim, u, trait):
    return trait in getattr(sim, 'active_traits', [{}, {}])[u.team]
