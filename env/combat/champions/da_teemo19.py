"""Teemo: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import modify_incoming_damage, on_death, on_kill, on_tick
from env.combat import overtime
from env.lib.hex import distance, neighbors
CHAMPION_ID = 'DA_Teemo19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 2.004,
 'effect_seconds': 0.89,
 'source_lock_seconds': 2.004,
 'estimate': True,
 'limitations': ['Zombies use estimated normal movement speed and pass through occupied hexes.',
                 'Repeated infections are assumed to stack independently.'],
 'mana_lock_seconds': 2.004,
 'source_cast_seconds': 2.004,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'ViralDamage': [85, 85, 130, 1337, 1337],
 'ZombieExplosionDamage': [70, 70, 105, 800, 800],
 'CastDamage': [460, 460, 725, 13337, 13337]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Passive: Attacks apply Viral, dealing <magicDamage>@ViralDamage@&nbsp;(%i:scaleAP%)</magicDamage> magic damage over 15 seconds. Infected enemies become zombies on death, seeking out unaffected enemies and exploding, dealing @ZombieExplosionDamage@&nbsp;(%i:scaleAP%) damage to adjacent enemies and applying Viral.\n\nActive: Launch a mushroom that applies Viral to enemies in a 3 hex radius and deals <magicDamage>@CastDamage@&nbsp;(%i:scaleAP%)</magicDamage> magic damage, reduced by 20% per hex away from the center.'

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

def _area(sim,u,center,radius):
    return [v for v in sim.enemies(u) if distance(v.pos,center)<=radius]

VIRAL_DURATION = 15
PERSIST_ON_ENEMY_DEATH = True

def _infect(sim, u, v):
    if not v.alive:
        return
    key = 'viral:' + v.uid
    u.champion_state[key] = u.champion_state.get(key, 0) + 1
    sim.dot(u, v, _ap(u, 'ViralDamage'), VIRAL_DURATION, 'magic', interval=.5)

    def expire():
        # A lethal final pulse leaves the infection for the next death check.
        if v.alive and key in u.champion_state:
            u.champion_state[key] -= 1
            if not u.champion_state[key]:
                del u.champion_state[key]

    sim.later(VIRAL_DURATION, expire)

def on_start(sim,u):
    sim.buff(u,'mana_regen',2)

def on_cast(sim,u,target):
    for v in _area(sim,u,target.pos,3):
        sim.damage(u,v,_ap(u,'CastDamage')*max(0,1-.2*distance(v.pos,target.pos)),'magic');_infect(sim,u,v)

def on_attack(sim,u,target):
    _infect(sim,u,target)

def on_enemy_death(sim, u, victim):
    if not u.champion_state.pop('viral:' + victim.uid, 0):
        return

    def seek(pos, deadline):
        fresh = [v for v in sim.nearest(u) if not u.champion_state.get('viral:' + v.uid)]
        target = min(fresh, key=lambda v: (distance(pos, v.pos), v.uid), default=None)
        if target and distance(pos, target.pos) > 1:
            step = min(neighbors(pos, u.team), key=lambda cell: distance(cell, target.pos))
            arrival = deadline + .25 / overtime.state(deadline)['movement_multiplier']
            if arrival <= sim.t + 1e-8:
                seek(step, arrival)
            else:
                sim.later(arrival - sim.t, lambda: seek(step, arrival))
            return
        for other in _area(sim, u, pos, 1):
            sim.damage(u, other, _ap(u, 'ZombieExplosionDamage'), 'magic')
            _infect(sim, u, other)

    start = sim.t + sim.dt
    sim.later(sim.dt, lambda: seek(victim.pos, start))
