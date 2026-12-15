"""Beach Pop: documented trait rules; unresolved parts are in audit.data.json."""
from env.combat.trait.helpers import *
TRAIT_ID = 'DA_OceanSong19'

def apply(sim,u,member,v,counts):
    register(u,TRAIT_ID,member,v)
    if u.initial_state.get('ocean_song_empowered',False):
        if member:sim.buff(u,'as',u.definition['base_stats']['attack_speed']*v['AttackSpeed'])
        def refresh():
            sim.heal(u,u.stat('max_hp')*v['HPRegen'])
            if member:mana(sim,u,v['ManaRegen'])
        recur(sim,u,TRAIT_ID,v['RegenEveryXSeconds'],refresh)
    if member and v['OceanBreezeHealing']:
        def breeze():sim.heal(u,u.stat('max_hp')*v['OceanBreezeHealing']);mana(sim,u,v['OceanBreezeMana'])
        recur(sim,u,TRAIT_ID,v['OceanBreezeAfterXSeconds'],breeze)
