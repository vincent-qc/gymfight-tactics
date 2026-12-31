"""Rell: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_start, on_attack, on_tick, modify_incoming_damage, on_death, on_kill
from env.combat.engine import distance
CHAMPION_ID = 'DA_Rell19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 2.439,
 'effect_seconds': 0.934,
 'source_lock_seconds': 4,
 'estimate': True,
 'limitations': ['Three speaker geometry overlaps unresolved; onecombined radius2wave persecond',
                 'Mounted form requires explicitstate.form; no guessed form transition'],
 'mana_lock_seconds': 4,
 'source_cast_seconds': 2.439,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'SlamSingleTargetDamageMultOfConeDamage': [120, 120, 120, 2000, 2000],
 'SlamDamageMultOfConeDamage': [180, 180, 180, 2000, 2000],
 'ShieldAmount': [650, 650, 800, 2000, 2000],
 'PercentArmorMRSpeakerDamage': [80, 80, 120, 1500, 1500]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Rhythm Blaster: For 4 seconds, gain <healing>@ShieldAmount@&nbsp;(%i:scaleAP%)</healing> Shield and summon 3 speakers. Each second, they blast a wave of sound, dealing <magicDamage>@PercentArmorMRSpeakerDamage@%&nbsp;(%i:scaleArmor%) + @PercentArmorMRSpeakerDamage@%&nbsp;(%i:scaleMR%)</magicDamage> magic damage to enemies hit.\n\nMetal Pony Club: Slam into a crowd of enemies, dealing @SlamSingleTargetDamageMultOfConeDamage@% of <magicDamage>@PercentArmorMRSpeakerDamage@%&nbsp;(%i:scaleArmor%) + @PercentArmorMRSpeakerDamage@%&nbsp;(%i:scaleMR%)</magicDamage> magic damage to the center enemy and @SlamDamageMultOfConeDamage@% of @PercentArmorMRSpeakerDamage@%&nbsp;(%i:scaleArmor%) + @PercentArmorMRSpeakerDamage@%&nbsp;(%i:scaleMR%) damage split among enemies within 2 hexes.\n\nCasts Rhythm Blaster while unmounted and Metal Pony Club while mounted.'

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

def _area(sim,u,center,radius):
    return [v for v in sim.enemies(u) if distance(v.pos,center)<=radius]

def _hit(sim,u,target,n,kind='magic',**kwargs):
    if u.alive and target.alive:return sim.damage(u,target,n,kind,**kwargs)
    return 0

def _after(sim,u,delay,fn):
    if delay<=0:
        if u.alive:fn()
    else:sim.later(delay,lambda:fn() if u.alive else None)

def on_cast(sim,u,target):
    n=_n(u,'PercentArmorMRSpeakerDamage')/100*(u.stat('armor')+u.stat('mr'))
    if u.champion_state.get('form','unmounted')=='mounted':
        sim.damage(u,target,n*_n(u,'SlamSingleTargetDamageMultOfConeDamage')/100,'magic')
        others=_area(sim,u,target.pos,2)
        for v in others:sim.damage(u,v,n*_n(u,'SlamDamageMultOfConeDamage')/100/max(1,len(others)),'magic')
    else:
        sim.shield(u,_ap(u,'ShieldAmount'),4)
        for i in range(4):
            _after(sim,u,i+1,lambda: [_hit(sim,u,v,n,'magic') for v in _area(sim,u,u.pos,2)])
