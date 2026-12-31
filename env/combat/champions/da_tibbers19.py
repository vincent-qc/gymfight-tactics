"""Tibbers: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_start, on_attack, modify_incoming_damage, on_death, on_kill
CHAMPION_ID = 'DA_Tibbers19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.738,
 'effect_seconds': 0.196,
 'source_lock_seconds': 4,
 'estimate': True,
 'limitations': ['Raw export HP zero, runtime 1000 locked from Set19 public reference',
                 'LinearASdecay sampled1s,notcontinuousclientcurve'],
 'mana_lock_seconds': 4,
 'source_cast_seconds': 0.738,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'EnrageHealth': [300, 300, 500, 800, 800], 'ShieldAP': [550, 550, 650, 800, 800]}
BASE_STATS_OVERRIDES = {'health': 1000}
SOURCE_DESCRIPTION = 'Passive: At <healing>30%</healing> Health or when your strongest Annie dies, become enraged, gaining @EnrageHealth@ max Health, 100% Attack Damage, and 200% Attack Speed that decays over 6 seconds.\n\nActive: Gain <healing>@ShieldAP@&nbsp;(%i:scaleAP%)</healing> Shield for <healing>4</healing> seconds. If enraged, refresh the decaying Attack Speed.'

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

def _base_as(u):
    return getattr(u,'base_as',u.stats['as'])

def _after(sim,u,delay,fn):
    if delay<=0:
        if u.alive:fn()
    else:sim.later(delay,lambda:fn() if u.alive else None)

def _enrage_speed(sim,u):
    generation=u.champion_state.get('enrage_speed_generation',0)+1
    u.champion_state['enrage_speed_generation']=generation
    old=u.champion_state.get('enrage_speed_bonus',0)
    amount=2*_base_as(u);sim.buff(u,'as',amount-old);u.champion_state['enrage_speed_bonus']=amount
    for second in range(1,7):
        def decay(second=second):
            if u.champion_state.get('enrage_speed_generation')!=generation:return
            next_bonus=amount*(1-second/6)
            sim.buff(u,'as',next_bonus-u.champion_state.get('enrage_speed_bonus',0));u.champion_state['enrage_speed_bonus']=next_bonus
        _after(sim,u,second,decay)

def on_cast(sim,u,target):
    sim.shield(u, _ap(u, 'ShieldAP'), 4, spell=True)
    if u.champion_state.get('enraged'):_enrage_speed(sim,u)

def on_tick(sim,u,dt):
    annies=[v for v in sim.units if v.team==u.team and v.cid=='DA_Annie19']
    strongest=max(annies,key=lambda v:(v.star,v.stat('max_hp'))) if annies else None
    if not u.champion_state.get('enraged') and (u.hp/u.stat('max_hp')<=.3 or strongest is not None and not strongest.alive):
        u.champion_state['enraged'] = True
        sim.grant_max_health(u, _n(u, 'EnrageHealth'))
        sim.buff(u, 'ad', u.base_ad)
        _enrage_speed(sim, u)
