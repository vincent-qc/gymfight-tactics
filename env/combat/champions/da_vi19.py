"""Vi: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_start, on_attack, on_tick, modify_incoming_damage, on_death, on_kill
from env.combat.patch19_2 import apply_spell
from env.combat.engine import distance
from env.combat.behavior import ability_ad_multiplier
CHAMPION_ID = 'DA_Vi19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.646,
 'effect_seconds': 0.305,
 'source_lock_seconds': 2,
 'estimate': True,
 'limitations': ['EDMupgraderequires explicitstate; slamcadenceinterpolatedexportedwindow'],
 'mana_lock_seconds': 2,
 'source_cast_seconds': 0.646,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'NumBonusAlliesForShield': [2, 2, 2, 10, 10],
 'BoardSlamsTotal': [5, 5, 5, 40, 40],
 'ShieldAmountAP': [300, 300, 400, 2500, 2500],
 'AllyShieldPercentAP': [125, 125, 165, 215, 215],
 'ADDamageOnTarget': [130, 130, 200, 1500, 1500],
 'ADDamageOnOtherUnits': [35, 35, 55, 500, 500]}
apply_spell(CHAMPION_ID, SOURCE_VARIABLES, PLAN)
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Summon 2 giant hologram fists. Gain <healing>@ShieldAmountAP@&nbsp;(%i:scaleAP%)</healing> Shield for <healing>2</healing> seconds and grant <healing>@AllyShieldPercentAP@&nbsp;(%i:scaleAP%)</healing> Shield to @NumBonusAlliesForShield@ nearby allies. Slam the target @BoardSlamsTotal@ times, each dealing <physicalDamage>@ADDamageOnTarget@%&nbsp;(%i:scaleAD%)</physicalDamage> physical damage to them and @ADDamageOnOtherUnits@%&nbsp;(%i:scaleAD%) damage to all other enemies within 2 hexes.\n\nEDM Upgrade: Slam one more time and heal 15% of damage dealt by this ability.'

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

def _ad(u,key):
    return _n(u,key)*ability_ad_multiplier(u)

def _area(sim,u,center,radius):
    return [v for v in sim.enemies(u) if distance(v.pos,center)<=radius]

def _after(sim,u,delay,fn):
    if delay<=0:
        if u.alive:fn()
    else:sim.later(delay,lambda:fn() if u.alive else None)

def _spacing(count):
    return max(0,PLAN['cast_seconds']-PLAN['effect_seconds'])/max(1,count-1)

def _upgrade(sim,u,name):
    tid={'heartsteel':'DA_Heartsteel19','edm':'DA_EDM19'}[name]
    state=getattr(sim,'active_traits',[{},{}])[u.team].get(tid,{})
    return bool(u.champion_state.get(name+'_upgrade') or u.traits_state.get(name+'_upgrade') or u.cid in state.get('upgraded_champions',[]))

def on_cast(sim,u,target):
    sim.shield(u, _ap(u, 'ShieldAmountAP'), 2, spell=True)
    for v in sorted([v for v in sim.allies(u) if v is not u],key=lambda v:distance(u.pos,v.pos))[:int(_n(u,'NumBonusAlliesForShield'))]:sim.shield(v,_ap(u,'AllyShieldPercentAP'),2)
    upgraded=_upgrade(sim,u,'edm');count=int(_n(u,'BoardSlamsTotal'))+int(upgraded)
    for i in range(count):
        def slam():
            lost=0
            if target.alive:lost+=sim.damage(u,target,_ad(u,'ADDamageOnTarget'),'physical')
            for v in _area(sim,u,target.pos,2):
                if v is not target:lost+=sim.damage(u,v,_ad(u,'ADDamageOnOtherUnits'),'physical')
            if upgraded:sim.heal(u,.15*lost,u)
        _after(sim,u,i*_spacing(count),slam)
