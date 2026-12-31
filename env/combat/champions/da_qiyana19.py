"""Qiyana: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_start, on_attack, on_tick, modify_incoming_damage, on_death, on_kill
from env.combat.engine import distance, neighbors
from env.combat.behavior import ability_ad_multiplier
CHAMPION_ID = 'DA_Qiyana19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1.501,
 'effect_seconds': 0.401,
 'source_lock_seconds': 1.501,
 'estimate': True,
 'limitations': ['Ringperiodunknown: no automatic randomcolor chosen; explicitstate.ring_color '
                 'enablesbonus',
                 'Linegeometry/dashend approximated'],
 'mana_lock_seconds': 1.501,
 'source_cast_seconds': 1.501,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'DamageAP': [30, 30, 45, 70, 70], 'DamageAD': [210, 210, 315, 475, 475]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = "Passive: Qiyana's ring changes color periodically, giving her Ability bonus effects.\n\nActive: Dash to strike enemies in a line, dealing <physicalDamage>@DamageAP@&nbsp;(%i:scaleAP%) + @DamageAD@%&nbsp;(%i:scaleAD%)</physicalDamage> physical damage to the target and 50% of @DamageAP@&nbsp;(%i:scaleAP%) + @DamageAD@%&nbsp;(%i:scaleAD%) to other enemies hit.\n\nRed: Deal 20% bonus damage.\nGreen: Heal for <healing>20%</healing> of damage dealt.\nBlue: Refund 10 Mana.\nGold: Gain 1 gold and randomly use another effect."

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

def _ad(u,key):
    return _n(u,key)*ability_ad_multiplier(u)

def _line(sim,u,target):
    span=distance(u.pos,target.pos)
    return [v for v in sim.enemies(u) if distance(u.pos,v.pos)+distance(v.pos,target.pos)<=span+1]

def _dash(sim,u,center):
    occupied={v.pos for v in sim.units if v.alive and v is not u}
    choices=[p for p in neighbors(center) if p not in occupied]
    if choices:
        old=u.pos;u.pos=min(choices,key=lambda p:(distance(u.pos,p),p));sim.emit('move',u,position=list(u.pos),previous=list(old))

def _mana(sim,u,n,reason):
    sim.gain_mana(u,n,u,reason=reason,ignore_lock=(reason=='qiyana_blue'))

def on_cast(sim,u,target):
    color=u.champion_state.get('ring_color')
    if color=='gold':
        u.champion_state['gold_estimate']=u.champion_state.get('gold_estimate',0)+1
        color=sim.rng.choice(['red','green','blue'])
    n=(_ap(u,'DamageAP')+_ad(u,'DamageAD'))*(1.2 if color=='red' else 1)
    lost=0
    for v in _line(sim,u,target):lost+=sim.damage(u,v,n if v is target else n*.5,'physical')
    if color=='green':sim.heal(u,.2*lost,u)
    if color=='blue':_mana(sim,u,10,'qiyana_blue')
    _dash(sim,u,target.pos)
