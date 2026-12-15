"""Ionic Spark: documented trait rules; unresolved parts are in audit.data.json."""
from env.combat.trait.helpers import *
TRAIT_ID = 'DA_IonicSpark19'

def apply(sim,u,member,v,counts):
    s=register(u,TRAIT_ID,member,v)
    if not member:return
    tier=sim.active_traits[u.team][TRAIT_ID]['tier']
    hp(sim,u,v['BonusHealthCol3'] if tier>=7 else v['BonusHealth'])
    def gift():
        sim.heal(u,u.stat('max_hp')*v['LetterHealPercent']);sim.buff(u,'as',u.definition['base_stats']['attack_speed']*v['LetterASGain'])
    recur(sim,u,TRAIT_ID,v['LetterFrequency'],gift)
