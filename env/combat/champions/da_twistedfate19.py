"""Twisted Fate: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_start, on_attack, on_tick, modify_incoming_damage, on_death, on_kill
from env.combat.patch19_2 import apply_spell
CHAMPION_ID = 'DA_TwistedFate19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0,
 'effect_seconds': 0,
 'source_lock_seconds': 0,
 'estimate': True,
 'limitations': ['Shop-cardlootoutsidecombat intentionallyomitted',
                 'Recastreplacesremainingcardcount; ASbonus mustnotstack—oncastremovespriorbonus'],
 'mana_lock_seconds': 0,
 'source_cast_seconds': 0,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'2MatchGold': [1, 1, 1, 100, 100],
 'PrimaryTargetDamage': [110, 110, 165, 2000, 2000],
 'APDamage': [30, 30, 45, 1000, 1000]}
apply_spell(CHAMPION_ID, SOURCE_VARIABLES, PLAN)
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Passive: At Combat Start, draw a card for each champion in the shop. If your shop has refreshed this round, gain loot based on the cards drawn!\n\n1 or 2 of a Kind: @2MatchGold@ Gold\n3 of a Kind: Random champion\n4 of a Kind: Mystery Box\n5 of a Kind: Royale Mystery Box!\n\nActive: The next 5 attacks gain 100% Attack Speed and are replaced with cards that deal <magicDamage>@PrimaryTargetDamage@&nbsp;(%i:scaleAP%)</magicDamage> magic damage to the target and <magicDamage>@APDamage@&nbsp;(%i:scaleAP%)</magicDamage> magic damage to 2 nearby enemies.'

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

def _base_as(u):
    return getattr(u,'base_as',u.stats['as'])

def on_cast(sim,u,target):
    old=u.champion_state.pop('cards_as_bonus',0)
    if old:sim.buff(u,'as',-old)
    
    u.champion_state['cards_remaining']=5
    sim.buff(u,'as',_base_as(u),None)
    u.champion_state['cards_as_bonus']=u.champion_state.get('cards_as_bonus',0)+_base_as(u)

def basic_attack(sim,u,target):
    if u.champion_state.get('cards_remaining',0)<=0:return False
    u.champion_state['cards_remaining']-=1
    sim.damage(u,target,_ap(u,'PrimaryTargetDamage'),'magic',label='attack')
    for v in [v for v in sim.nearest(u) if v is not target][:2]:sim.damage(u,v,_ap(u,'APDamage'),'magic',label='passive')
    if u.champion_state['cards_remaining']==0:
        sim.buff(u,'as',-u.champion_state.pop('cards_as_bonus',0))
    return True
