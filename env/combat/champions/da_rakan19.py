"""Rakan: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.champions import on_start, on_attack, on_tick, modify_incoming_damage, on_death, on_kill
from env.combat.engine import distance, neighbors
CHAMPION_ID = 'DA_Rakan19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1.135,
 'effect_seconds': 0.421,
 'source_lock_seconds': 1.135,
 'estimate': True,
 'limitations': ['Dashgroupselection andbriefknockup0.25sapproximate',
                 'Clone creation not specified by abilitytext; removed unconditional fabricated '
                 'clones'],
 'mana_lock_seconds': 1.135,
 'source_cast_seconds': 1.135,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'NumFeathers': [8, 8, 8, 32, 32], 'APDamage': [125, 125, 210, 2400, 2400]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Dash to a nearby group of enemies, then fling @NumFeathers@ feathers split amongst enemies within 1 hex, each dealing <magicDamage>@APDamage@&nbsp;(%i:scaleAP%)</magicDamage> magic damage.\n\nThe main Rakan hits enemies within 2 hexes and briefly knocks up them up.'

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

def _hit(sim,u,target,n,kind='magic',**kwargs):
    if u.alive and target.alive:return sim.damage(u,target,n,kind,**kwargs)
    return 0

def on_cast(sim,u,target):
    _dash(sim,u,target.pos)
    radius=2 if not u.champion_state.get('rakan_clone') else 1
    choices=_area(sim,u,u.pos,radius)
    for i in range(int(_n(u,'NumFeathers'))):
        if choices:_hit(sim,u,choices[i%len(choices)],_ap(u,'APDamage'),'magic')
    if radius==2:
        for v in choices:sim.cc(v,'stun',.25)
