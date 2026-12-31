"""Vladimir: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_attack, modify_incoming_damage, on_death, on_kill
from env.combat.patch19_2 import apply_spell
from env.combat.engine import distance
CHAMPION_ID = 'DA_Vladimir19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.961,
 'effect_seconds': 0.143,
 'source_lock_seconds': 0.961,
 'estimate': True,
 'limitations': ['Chandelierepicenter choosescurrenttarget; exactselectionnotexported'],
 'mana_lock_seconds': 0.961,
 'source_cast_seconds': 0.961,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'PassiveOmnivamp': [30, 30, 30, 100, 100],
 'NumCastsForChandelier': [5, 5, 5, 1, 1],
 'APDamage': [110, 110, 165, 999, 999],
 'ChandelierDamage': [400, 400, 640, 9999, 9999]}
apply_spell(CHAMPION_ID, SOURCE_VARIABLES, PLAN)
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Passive: Gain @PassiveOmnivamp@% Omnivamp. Debuffed enemies are Captivated.\n\nActive: Deal <magicDamage>@APDamage@&nbsp;(%i:scaleAP%)</magicDamage> magic damage to the 3 nearest enemies and Captivate them for 3 seconds.\n\nEvery @NumCastsForChandelier@th cast, drop a chandelier on the board. It deals <magicDamage>@ChandelierDamage@&nbsp;(%i:scaleAP%)</magicDamage> magic damage to all enemies, reduced by 10% per hex they are away from the epicenter.\n\nDebuffs: Burn, Wound, Shred, Sunder, Mana Reave, Weaken, Slow, Vunerable'

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

def on_start(sim,u):
    sim.buff(u,'vamp',_n(u,'PassiveOmnivamp')/100)

def on_cast(sim,u,target):
    for v in sim.nearest(u)[:3]:sim.damage(u,v,_ap(u,'APDamage'),'magic');sim.cc(v,'captivated',3)
    if u.casts%int(_n(u,'NumCastsForChandelier'))==0:
        for v in sim.enemies(u):sim.damage(u,v,_ap(u,'ChandelierDamage')*max(0,1-.1*distance(v.pos,target.pos)),'magic')

def on_tick(sim,u,dt):
    for v in sim.enemies(u):
        if any(v.status.get(k,0)>sim.t for k in ('burn','wound','shred','sunder','mana_reave','weaken','weaken_amp','slow','vulnerable')):sim.cc(v,'captivated',dt)
