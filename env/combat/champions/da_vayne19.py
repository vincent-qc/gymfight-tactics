"""Vayne: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_start, on_attack, on_tick, modify_incoming_damage, on_death, on_kill
from env.combat.engine import distance
from env.lib.hex import to_local
from env.combat.behavior import ability_ad_multiplier
CHAMPION_ID = 'DA_Vayne19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.697,
 'effect_seconds': 0.073,
 'source_lock_seconds': 0.697,
 'estimate': True,
 'limitations': ['Tumble radius and landing priorities estimated from batch005.'],
 'mana_lock_seconds': 0.697,
 'source_cast_seconds': 0.697,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'PercentMaxHealthDamage': [1.5, 1.5, 2.5, 20, 20], 'DamageAD': [175, 175, 265, 2400, 2400]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = "Passive: On cast or when hit, tumble and gain 40%&nbsp;(%i:scaleAP%) Durability for 2 seconds. (4 second cooldown)\n\nActive: Gain demonic power, enhancing the next 3 attacks to deal <physicalDamage>@DamageAD@%&nbsp;(%i:scaleAD%)</physicalDamage> physical damage + @PercentMaxHealthDamage@% of the target's max Health as true damage."

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ad(u,key):
    return _n(u,key)*ability_ad_multiplier(u)

def _dash(sim,u,center):
    # Estimated from batch005 back-row displacements. The damage source
    # can be distant, so keep an existing attack target when possible.
    enemies=sim.enemies(u)
    if not enemies:return
    focus=next((v.pos for v in enemies if v.uid==u.target),center)
    occupied={v.pos for v in sim.units if v.alive}
    cells=[(r,c) for r in range(8) for c in range(7)]
    choices=[p for p in cells if p not in occupied and 0<distance(u.pos,p)<=3]
    if not choices:return
    def score(p):
        reach=max(0,distance(p,focus)-u.stat('range'))
        safety=min(distance(p,v.pos) for v in enemies)
        row,col=to_local(u.team,p)
        return reach,-safety,-row,-distance(u.pos,p),col
    old=u.pos
    u.pos=min(choices,key=score)
    sim.emit('move',u,position=list(u.pos),previous=list(old))

def _vayne_tumble(sim,u,target):
    if sim.t<u.champion_state.get('vayne_tumble_ready',0):return
    u.champion_state['vayne_tumble_ready']=round(sim.t+4,8)
    sim.buff(u,'durability',.4*u.stat('ap')/100,2);_dash(sim,u,target.pos)

def on_cast(sim,u,target):
    u.champion_state['vayne_shots']=3;_vayne_tumble(sim,u,target)

def basic_attack(sim,u,target):
    if u.champion_state.get('vayne_shots',0)<=0:return False
    u.champion_state['vayne_shots']-=1
    sim.damage(u,target,_ad(u,'DamageAD'),'physical',label='attack')
    sim.damage(u,target,_n(u,'PercentMaxHealthDamage')/100*target.stat('max_hp'),'true',label='passive')
    return True

def on_damaged(sim,u,source,amount,label):
    if amount>0 and u.hp>0:_vayne_tumble(sim,u,source)
