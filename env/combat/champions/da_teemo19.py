"""Teemo: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import modify_incoming_damage, on_death, on_kill
from env.combat.engine import distance
CHAMPION_ID = 'DA_Teemo19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 2.004,
 'effect_seconds': 0.89,
 'source_lock_seconds': 2.004,
 'estimate': True,
 'limitations': ['Zombie walking notimplemented; explosion occurs atcorpse afternexttick',
                 'Repeatedinfection stacking/refresh sourceunspecified; currentstacksDOTs'],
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

def on_tick(sim,u,dt):
    for v in list(sim.units):
        key='viral:'+v.uid
        if not v.alive and u.champion_state.pop(key,False):
            for other in _area(sim,u,v.pos,1):
                sim.damage(u,other,_ap(u,'ZombieExplosionDamage'),'magic');_infect(sim,u,other)
