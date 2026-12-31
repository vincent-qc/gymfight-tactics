"""Nunu & Willump: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_attack, modify_incoming_damage, on_death, on_kill
from env.combat.engine import distance, neighbors
CHAMPION_ID = 'DA_Nunu19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.333,
 'effect_seconds': 0.5,
 'source_lock_seconds': 0.333,
 'estimate': True,
 'limitations': ['Rolling path/contact timing approximated by1speriodic radius anddash',
                 'Damagegrowth chooses multiplicative30%percast; exact source stacking unspecified',
                 'Size-to-hex radiusquantization approximatescontinuouscollision'],
 'mana_lock_seconds': 0.333,
 'source_cast_seconds': 0.333,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'ManaRegen': [10, 10, 10, 40, 40],
 'SizeDamageIncrease': [30, 30, 30, 200, 200],
 'Damage': [120, 120, 180, 1500, 1500]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Passive: Gain @ManaRegen@ Mana Regen. Slowly roll around a disco ball, dealing <magicDamage>@Damage@&nbsp;(%i:scaleAP%)</magicDamage> magic damage to all enemies it passes through.\n\nActive: For the rest of combat, move faster and increase the size and damage of the disco ball by @SizeDamageIncrease@%.'

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

def _area(sim,u,center,radius):
    return [v for v in sim.enemies(u) if distance(v.pos,center)<=radius]

def _dash(sim,u,center):
    occupied={v.pos for v in sim.units if v.alive and v is not u}
    choices=[p for p in neighbors(center) if p not in occupied]
    if choices:
        old=u.pos;u.pos=min(choices,key=lambda p:(distance(u.pos,p),p));sim.emit('move',u,position=list(u.pos),previous=list(old))

def _period(u,key,period,dt):
    elapsed=u.champion_state.get(key,0)+dt
    if elapsed+1e-8>=period:
        u.champion_state[key]=elapsed-period;return True
    u.champion_state[key]=elapsed;return False

def on_start(sim,u):
    sim.buff(u,'mana_regen',_n(u,'ManaRegen'))
    u.status['disarm']=999999

def on_cast(sim,u,target):
    u.champion_state['disco_growth']=u.champion_state.get('disco_growth',0)+1

def on_tick(sim,u,dt):
    if _period(u,'roll_tick',1,dt):
        growth=u.champion_state.get('disco_growth',0)
        for v in _area(sim,u,u.pos,1+int(growth*_n(u,'SizeDamageIncrease')/100)):
            sim.damage(u,v,_ap(u,'Damage')*(1+_n(u,'SizeDamageIncrease')/100)**growth,'magic',label='passive')
        choices=sim.nearest(u)
        if choices:_dash(sim,u,choices[0].pos)

INTRINSIC_STATUSES = ('disarm',)
