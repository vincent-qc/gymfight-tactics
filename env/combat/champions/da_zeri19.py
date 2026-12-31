"""Zeri: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_attack, on_tick, modify_incoming_damage, on_death, on_kill
from env.combat.engine import distance, neighbors
from env.combat.behavior import ability_ad_multiplier
from env.combat.projectiles import ray_hits, relocate
from env.lib.hex import landing_key
CHAMPION_ID = 'DA_Zeri19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.4,
 'effect_seconds': 0.074,
 'source_lock_seconds': 0.4,
 'estimate': True,
 'limitations': ['Dashtrajectoryandlasercollisionapproximatedline; shots uniformlyspaced'],
 'mana_lock_seconds': 0.4,
 'source_cast_seconds': 0.4,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'LaserDamageAP': [30, 30, 45, 500, 500], 'LaserDamageAD': [125, 125, 190, 1000, 1000]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Quickly dash around the arena, aiming 6 lasers at the current target. Lasers fire in rapid succession, each dealing <physicalDamage>@LaserDamageAP@&nbsp;(%i:scaleAP%) + @LaserDamageAD@%&nbsp;(%i:scaleAD%)</physicalDamage> physical damage to enemies hit and ignoring 35% of their Armor.'

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

def _ad(u,key):
    return _n(u,key)*ability_ad_multiplier(u)

def _hit(sim,u,target,n,kind='magic',**kwargs):
    if u.alive and target.alive:return sim.damage(u,target,n,kind,**kwargs)
    return 0

def _after(sim,u,delay,fn):
    if delay<=0:
        if u.alive:fn()
    else:sim.later(delay,lambda:fn() if u.alive else None)

def _spacing(count):
    return max(0,PLAN['cast_seconds']-PLAN['effect_seconds'])/max(1,count-1)

def on_start(sim,u):
    sim.buff(u,'mana_regen',2)

def on_cast(sim, u, target):
    # Approximate the path with two lateral dashes, keeping the target in range.
    visited = {u.pos}
    def fire(i):
        aim = target if target.alive else next(iter(sim.nearest(u)), None)
        if not aim:
            return
        if i in (0, 3) and u.status.get('root', 0) <= sim.t:
            occupied = {v.pos for v in sim.units if v.alive}
            choices = [p for p in neighbors(u.pos) if p not in occupied and p not in visited
                       and distance(p, aim.pos) <= u.stat('range')]
            if choices:
                current = distance(u.pos, aim.pos)
                pos = min(choices, key=lambda p: (abs(distance(p, aim.pos) - current),
                                                  landing_key(u.team, u.pos, p)))
                relocate(sim, u, pos, 'zeri_dash')
                visited.add(pos)
        for v in ray_hits(sim, u, u.pos, aim.pos, width=.2):
            _hit(sim, u, v, _ad(u, 'LaserDamageAD') + _ap(u, 'LaserDamageAP'), 'physical', armor_ignore=.35)
    for i in range(6):
        _after(sim, u, i * _spacing(6), lambda i=i: fire(i))
