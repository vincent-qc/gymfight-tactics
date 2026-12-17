"""Kayn: sourced AD/AP damage and dash/line; landing/width are explicit estimates."""
import math
from env.combat.behavior import attack_plan, distance
from env.lib.hex import xy
from env.combat.projectiles import segment_hits
from env.combat.trait.da_heartsteel19 import upgraded
CHAMPION_ID = 'DA_Kayn19'
PLAN = {'cast': [{'kind': 'physical',
           'values': [105.0, 160.0, 240.0],
           'targets': 'line',
           'radius': 2,
           'hits': 1,
           'scaling': 'ad_ratio',
           'terms': [{'values': [105.0, 160.0, 240.0], 'scaling': 'ad_ratio'},
                     {'values': [15.0, 25.0, 45.0], 'scaling': 'ap'}],
           'enabled': True}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.73,
 'estimate': True,
 'limitations': ['Dash endpoint is nearest in-board hex on the two-hex ray; landing is the '
                 'nearest unoccupied corridor hex. Line radius0.25hex is estimated.'],
 'line_length_hex': 2,
 'line_radius_hex': 0.25,
 'effect_seconds': 0.459,
 'mana_lock_seconds': 0.73,
 'source_cast_seconds': 0.73,
 'source_lock_seconds': 0.73,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'SpellPhysicalDamage': [105, 105, 160, 240, 240], 'SpellMagicDamage': [15, 15, 25, 45, 45]}

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    if u.champion_state.get('shadow_assassin'):
        sim.damage(u,target,u.stat('ad')*.35,'magic',label='passive')

def _path(sim, u, target):
    start=u.pos; sx,sy=xy(start); tx,ty=xy(target.pos)
    length=math.hypot(tx-sx,ty-sy)
    if not length:return start,start
    dx,dy=(tx-sx)/length,(ty-sy)/length
    reach=PLAN['line_length_hex']; desired=(sx+reach*dx,sy+reach*dy)
    cells=[(r,c) for r in range(8) for c in range(7) if distance(start,(r,c))<=reach]
    end=min(cells,key=lambda p:((xy(p)[0]-desired[0])**2+(xy(p)[1]-desired[1])**2,p))
    ex,ey=xy(end); span=math.hypot(ex-sx,ey-sy)
    if not span:return end,start
    dx,dy=(ex-sx)/span,(ey-sy)/span
    occupied={v.pos for v in sim.units if v.alive and v is not u}
    choices=[]
    for p in cells:
        if p in occupied:continue
        px,py=xy(p);vx,vy=px-sx,py-sy;along=vx*dx+vy*dy
        if -.000001<=along<=span+.000001 and abs(vx*dy-vy*dx)<=.5:
            choices.append(p)
    landing=min(choices,key=lambda p:((xy(p)[0]-ex)**2+(xy(p)[1]-ey)**2,p)) if choices else start
    return end,landing


def on_cast(sim, u, target):
    if target is None or not target.alive:
        target=next(iter(sim.nearest(u)),None)
    if target is None:return
    from env.combat.behavior import value
    end,landing=_path(sim,u,target)
    victims=segment_hits(sim,u,end,PLAN['line_radius_hex'])
    raw=value(u,PLAN['cast'][0])
    sim.emit('cast_geometry',u,target,endpoint=list(end),landing=list(landing),
             victims=[v.uid for v in victims],approximate_geometry=True)
    if landing!=u.pos:
        old=u.pos;u.pos=landing
        sim.emit('move',u,position=list(landing),previous=list(old),reason='kayn_dash')
    for victim in victims:
        sim.damage(u,victim,raw,'physical')
        if u.champion_state.get('shadow_assassin') and victim.alive:
            sim.damage(u,victim,raw*.35,'magic')

def on_tick(sim, u, dt):
    if upgraded(sim, u) and not u.champion_state.get('shadow_assassin') and u.hp/u.stat('max_hp')<=.7:
        u.champion_state['shadow_assassin']=True;sim.cc(u,'untargetable',.5)

def modify_incoming_damage(sim, u, amount):
    return amount

def on_death(sim, u):
    return False

def on_kill(sim, u, target):
    pass


BASE_STATS_OVERRIDES = {}

def _packet(sim, u, target, index, multiplier=1):
    from env.combat.behavior import value
    op = PLAN['cast'][index]
    n = value(u, op) * multiplier
    if op['kind'] == 'heal': return sim.heal(target, n, u)
    if op['kind'] == 'shield': return sim.shield(target, n, op.get('duration', 4))
    return sim.damage(u, target, n, op['kind'])

def _active(sim, u, trait):
    return trait in getattr(sim, 'active_traits', [{}, {}])[u.team]
