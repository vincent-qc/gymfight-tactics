"""Hyperpop: documented trait rules; unresolved parts are in audit.data.json."""
from env.combat.trait.helpers import *
TRAIT_ID = 'DA_GlitterBomb19'

def apply(sim,u,member,v,counts):
    register(u,TRAIT_ID,member,v)
    if member:
        level=u.initial_state.get('hype_level',0)
        hp(sim,u,v['BaseHealth']+level*v['FlatHealthPerHypeLevel'])
        sim.buff(u,'as',u.definition['base_stats']['attack_speed']*(v['BaseAttackSpeed']+level*v['AttackSpeedPerHypeLevel']))
