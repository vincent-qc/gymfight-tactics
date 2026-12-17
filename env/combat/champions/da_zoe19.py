"""Zoe: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.engine import distance, neighbors
CHAMPION_ID = 'DA_Zoe19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1.814,
 'effect_seconds': 0.288,
 'source_lock_seconds': 1.814,
 'estimate': True,
 'projectile_radius_hex': .25,
 'limitations': ['First enemy collision implemented on redirected segment; projectile width uses an estimated0.25hex radius.',
                 'Backward leg, curved flight, travel time and ricochet path remain approximated.'],
 'mana_lock_seconds': 1.814,
 'source_cast_seconds': 1.814,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'SpellDamageAP': [470, 470, 705, 1200, 1200]}
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = 'Fire a paddle ball backwards and redirect it towards the farthest enemy, dealing <magicDamage>@SpellDamageAP@&nbsp;(%i:scaleAP%)</magicDamage> magic damage to the first enemy hit. If they die, the ball ricochets, dealing excess damage to the next enemy hit.'

def _n(u,key):
    return SOURCE_VARIABLES[key][u.star]

def _ap(u,key):
    return _n(u,key)*u.stat('ap')/100

def _ad(u,key):
    return _n(u,key)*u.stat('ad')/100

def _base_as(u):
    return getattr(u,'base_as',u.stats['as'])

def _area(sim,u,center,radius):
    return [v for v in sim.enemies(u) if distance(v.pos,center)<=radius]

def _line(sim,u,target):
    span=distance(u.pos,target.pos)
    return [v for v in sim.enemies(u) if distance(u.pos,v.pos)+distance(v.pos,target.pos)<=span+1]

def _dash(sim,u,center):
    occupied={v.pos for v in sim.units if v.alive and v is not u}
    choices=[p for p in neighbors(center) if p not in occupied]
    if choices:
        old=u.pos;u.pos=min(choices,key=lambda p:(distance(u.pos,p),p));sim.emit('move',u,position=list(u.pos),previous=list(old))

def _hit(sim,u,target,n,kind='magic',**kwargs):
    if u.alive and target.alive:return sim.damage(u,target,n,kind,**kwargs)
    return 0

def _after(sim,u,delay,fn):
    if delay<=0:
        if u.alive:fn()
    else:sim.later(delay,lambda:fn() if u.alive else None)

def _spacing(count):
    return max(0,PLAN['cast_seconds']-PLAN['effect_seconds'])/max(1,count-1)

def _period(u,key,period,dt):
    elapsed=u.champion_state.get(key,0)+dt
    if elapsed+1e-8>=period:
        u.champion_state[key]=elapsed-period;return True
    u.champion_state[key]=elapsed;return False

def _mana(sim,u,n,reason):
    sim.gain_mana(u,n,u,reason=reason,ignore_lock=(reason=='qiyana_blue'))

def _upgrade(sim,u,name):
    tid={'heartsteel':'DA_Heartsteel19','edm':'DA_EDM19'}[name]
    state=getattr(sim,'active_traits',[{},{}])[u.team].get(tid,{})
    return bool(u.champion_state.get(name+'_upgrade') or u.traits_state.get(name+'_upgrade') or u.cid in state.get('upgraded_champions',[]))

def _execute(sim,u,v):
    return sim.execute(u,v)

def on_start(sim,u):
    sim.buff(u,'mana_regen',2)

def on_cast(sim,u,target):
    choices=sorted(sim.enemies(u),key=lambda v:(-distance(u.pos,v.pos),v.uid))
    if not choices:return
    aimed=choices[0]
    from env.combat.projectiles import segment_hits
    hits=segment_hits(sim,u,aimed.pos,PLAN['projectile_radius_hex'])
    if not hits:return
    v=hits[0];raw=_ap(u,'SpellDamageAP')
    sim.emit('projectile_collision',u,v,aimed_target=aimed.uid,projectile='zoe_paddle_ball',approximate_geometry=True)
    start=len(sim.events)
    sim.damage(u,v,raw,'magic')
    packet=next((e for e in sim.events[start:] if e['kind']=='damage' and e['source']==u.uid and e['target']==v.uid and e.get('label')=='ability'),{})
    excess=packet.get('calculation',{}).get('overkill',0)
    if not v.alive:
        others=[x for x in sim.nearest(u) if x is not v]
        if others:sim.damage(u,others[0],excess,'magic')

def on_attack(sim,u,target):
    pass

def on_tick(sim,u,dt):
    pass

def modify_incoming_damage(sim,u,amount):
    return amount

def on_death(sim,u):
    return False

def on_kill(sim,u,target):
    pass
