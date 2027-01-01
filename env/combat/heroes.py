from env.lib.paths import ROOT
"""Set19 hero variants: pinned facts plus explicitly audited timing/geometry assumptions."""
from copy import deepcopy
import json
from pathlib import Path
from env.lib.hex import landing_key

PROFILES=json.loads((ROOT.parent / 'data/rules/hero_augments.data.json').read_text())['profiles']
# Patch 19.2 hero balance.
PROFILES['olaf']['published']['damage']=[165,250,400,680]
PROFILES['elise']['published']['tank_bonus']=.4
# Transformed casters start empty even when the normal unit starts with mana.
for _mode in ('lillia', 'annie'):
    PROFILES[_mode]['base_stats']['starting_mana'] = 0.


def ability(profile):
    a=deepcopy(profile['published'])
    for key,value in profile['assumptions'].items():
        if type(value)in(int,float):a[key]=value
    a.setdefault('mana_lock_seconds',a['cast_seconds']);a.setdefault('effect_seconds',a['cast_seconds'])
    return a


def prepare_hero(sim,team,cid,p,ctx):
    from env.combat.augments import units, context_number
    candidates=[u for u in units(sim,team)if u.cid==p['champion']]
    if not candidates:return
    u=max(candidates,key=lambda u:(u.star,len(u.items),u.base_ad,u.uid));mode=p['mode'];profile=PROFILES[mode]
    from env.combat.domain import apply_fields
    values = sim.parameter_values.get(cid, {})
    a = ability(profile)
    apply_fields(a, values, 'ability')
    overrides=ctx.get('ability',{})
    if not isinstance(overrides,dict):raise ValueError('Hero ability overrides must be a mapping')
    for key,value in overrides.items():
        if isinstance(value,(int,float)):context_number(overrides,key)
    a.update(overrides)
    s=profile['base_stats'].copy()
    apply_fields(s, values, 'stats')
    u.definition=deepcopy(u.definition)
    u.definition['base_stats'].update(s);u.definition['traits']=sorted(set(profile['traits'])|set(u.initial_state.get('additional_traits',[])))
    u.definition['role_source']='Attack Marksman'if mode=='olaf'else 'Magic Caster'if mode=='annie'else 'Attack Fighter'if mode in('sett','renekton')else 'Magic Fighter'if mode=='lillia'else 'Magic Assassin'
    u.base_ad=s['attack_damage']*1.5**(u.star-1);u.base_hp=s['health']*1.8**(u.star-1);u.base_as=s['attack_speed']
    u.stats.update(ad=u.base_ad,max_hp=u.base_hp);u.stats['as']=u.base_as
    u.stats.update(armor=s['armor'],mr=s['magic_resist'],range=a.get('range',s['attack_range']),max_mana=a.get('max_mana',s['max_mana']))
    u.mana=min(u.stat('max_mana'),a.get('starting_mana',s['starting_mana']))
    u.kernel_state['augment_champion_hp_multiplier']=1.
    from env.combat.augments import CATALOG
    u.definition['ability']['name']=a.get('name',CATALOG[cid]['name'])
    kills=context_number(ctx,'kills_before',0)
    u.kernel_state['augment_hero']={'id':cid,'mode':mode,'ability':a,'kills':0,'permanent_true_damage':context_number(a,'permanent_true_damage',kills*a.get('true_damage_per_kill',0)),
        'input_assumptions':['kills_before not supplied; zero previous kills assumed']if mode=='kennen'and 'kills_before'not in ctx and 'permanent_true_damage'not in a else [],'overrides':deepcopy(overrides)}


def amount(u,key,target=None):
    h=u.kernel_state['augment_hero'];a=h['ability'];value=a[key]
    value=value[u.star-1]if isinstance(value,list)else value
    mode=h['mode'];attack=mode in('olaf','sett','renekton')
    ad=u.stat('ad')/max(1,u.base_ad)
    if mode in('olaf','sett')and key=='damage':return value*(ad+u.stat('ap')/100)/2
    return value*(ad if attack else u.stat('ap')/100)


def target_for(sim,u,target):
    return target if target and target.alive and target.status.get('untargetable',0)<=sim.t else next(iter(sim.nearest(u)),None)


def relocate(sim,u,target,max_distance=None):
    from env.combat.engine import distance, neighbors
    occupied={v.pos for v in sim.units if v.alive and v is not u}
    choices=[p for p in neighbors(target.pos)if p not in occupied and(max_distance is None or distance(u.pos,p)<=max_distance)]
    if not choices:return
    old=u.pos;u.pos=min(choices,key=lambda p:landing_key(u.team,old,p))
    sim.emit('move',u,position=list(u.pos),previous=list(old),reason='hero_augment')


def segment_distance(point,start,end):
    from env.combat.engine import cube
    p,a,b=map(cube,(point,start,end));delta=[y-x for x,y in zip(a,b)];norm=sum(x*x for x in delta)
    t=max(0,min(1,sum((x-y)*z for x,y,z in zip(p,a,delta))/norm))if norm else 0
    return max(abs(x-(y+t*z))for x,y,z in zip(p,a,delta))


def sett_hit(sim,u,target,value,cascade=False):
    from env.combat.engine import distance, cube
    if not target.alive:return
    a=u.kernel_state['augment_hero']['ability'];origin=u.pos;impact=target.pos
    sim.damage(u,target,value,'physical',label='ability')
    if not target.alive or target.hp/target.stat('max_hp')>=a['execute_threshold']:return
    sim.execute(u,target,label='augment_execute')
    if target.alive:return
    # Published line knockback and cascade; exact corpse speed/width is not published.
    direction=[x-y for x,y in zip(cube(impact),cube(origin))]
    if not any(direction):return
    candidates=[]
    for v in sim.enemies(u):
        delta=[x-y for x,y in zip(cube(v.pos),cube(impact))]
        if sum(x*y for x,y in zip(delta,direction))<=0:continue
        cross=[delta[1]*direction[2]-delta[2]*direction[1],delta[2]*direction[0]-delta[0]*direction[2],delta[0]*direction[1]-delta[1]*direction[0]]
        if max(abs(x)for x in cross)<=max(abs(x)for x in direction):candidates.append(v)
    for v in sorted(candidates,key=lambda v:(distance(impact,v.pos),v.uid)):
        if v.alive:sett_hit(sim,u,v,amount(u,'corpse_damage',v),True)


def bite(sim,u,target,multiplier=1):
    from env.combat.engine import distance
    if not u.alive or not target or not target.alive:return
    h=u.kernel_state['augment_hero'];a=h['ability'];h['biting']=True
    # A death reaction cannot add a previously hidden unit to this bite's chain.
    eligible = set(sim.nearest(u))
    sim.damage(u,target,amount(u,'damage')*multiplier*(1+a['tank_bonus']if 'Tank'in target.definition['role_source']else 1),'magic',label='ability')
    h['biting']=False
    if target.alive:return
    candidates = [v for v in sim.nearest(u) if v in eligible and distance(u.pos, v.pos) <= a['recast_range']]
    if not candidates:return
    v=min(candidates,key=lambda v:(v.hp,v.uid));delay=a['recast_seconds']
    until = round(sim.t + delay, 8)
    u.status['untargetable'] = max(u.status.get('untargetable', 0), until)
    u.next_action = max(u.next_action, until)
    u.mana_locked_until = max(u.mana_locked_until, until)
    def recast():
        if not u.alive:return
        if u.status.get('untargetable', 0) <= until:
            u.status.pop('untargetable', None)
        if v.alive and v.status.get('untargetable', 0) <= sim.t:
            relocate(sim, u, v)
            bite(sim, u, v, a['recast_multiplier'])
    sim.later(delay,recast)


def dust(sim,u,target):
    a=u.kernel_state['augment_hero']['ability'];entries=target.kernel_state.setdefault('dream_dust',{}).setdefault(u.uid,[])
    entries[:]=[t for t in entries if t>sim.t]
    entries.append(round(sim.t+a['dust_seconds'],8))
    sim.dot(u,target,amount(u,'dust_damage'),a['dust_seconds'])


def cast(sim,u,target):
    from env.combat.engine import distance
    from env.combat.augments import units
    h=u.kernel_state['augment_hero'];a=h['ability'];mode=h['mode'];target=target_for(sim,u,target)
    if mode=='olaf':
        h['casts']=h.get('casts',0)+1;h['axes']=a['axes']+(h['casts']-1)*a['extra_axes_per_cast']
        # The exact lock policy is an explicit assumption, not a sourced coefficient.
        h['axe_lock']=True;u.mana_locked_until=1000
        sim.emit('hero_axes',u,count=h['axes']);return
    if not target:return
    if mode=='sett':
        value=amount(u,'damage',target)
        from env.combat.trait.da_heartsteel19 import upgraded
        if 'Tank' in target.definition['role_source'] and upgraded(sim, u):
            # Conditional +45% AD affects the assumed AD part of the mixed formula.
            value+=a['damage'][u.star-1]*a['tank_ad_bonus']/2
        sett_hit(sim,u,target,value)
    elif mode=='elise':bite(sim,u,target)
    elif mode=='kennen':
        choices=[v for v in sim.nearest(u)if distance(u.pos,v.pos)<=a['dash_range']]
        destination=max(choices,key=lambda v:(distance(u.pos,v.pos),v.uid),default=target)
        old=u.pos
        if choices:relocate(sim,u,destination,a['dash_range'])
        hit=[v for v in sim.enemies(u)if segment_distance(v.pos,old,u.pos)<=1]
        for v in hit:sim.damage(u,v,amount(u,'storm_damage'),'magic',label='ability')
        def lightning():
            if not u.alive:return
            for v in hit:
                if not v.alive:continue
                sim.damage(u,v,amount(u,'damage'),'magic',label='ability')
                if v.alive and h['permanent_true_damage']:sim.damage(u,v,h['permanent_true_damage'],'true',label='augment')
        sim.later(a['lightning_delay'],lightning)
    elif mode=='lillia':
        occupied={v.pos for v in sim.units if v.alive and v is not u};options=[]
        for row in range(8):
            for col in range(7):
                pos=(row,col)
                if pos in occupied or distance(u.pos,pos)>a['dash_range']:continue
                near=[v for v in sim.enemies(u)if distance(pos,v.pos)<=1]
                if near:
                    stacks=sum(sum(t>sim.t for t in v.kernel_state.get('dream_dust',{}).get(u.uid,[]))for v in near)/len(near)
                    options.append(((stacks,-len(near),landing_key(u.team,u.pos,pos)),pos))
        if options:
            old=u.pos;u.pos=min(options)[1];sim.emit('move',u,position=list(u.pos),previous=list(old),reason='hero_augment')
        for v in sim.enemies_in_radius(u, 1):
            sim.damage(u,v,amount(u,'damage'),'magic',label='ability')
            if v.alive:dust(sim,u,v)
    elif mode=='annie':
        nearby = (v for v in sim.nearest(u)
                  if v is not target and distance(v.pos, target.pos) <= a['secondary_range'])
        others = sorted(nearby, key=lambda v: (distance(v.pos, target.pos), v.uid))[:a['secondary_targets']]
        sim.damage(u,target,amount(u,'damage'),'magic',label='ability')
        for v in others:sim.damage(u,v,amount(u,'secondary_damage'),'magic',label='ability')
    elif mode=='renekton':
        for i in range(a['hits']):
            def smack(v=target):
                if u.alive and v.alive and u.status.get('stun',0)<=sim.t:sim.damage(u,v,amount(u,'damage'),'physical',label='ability')
            sim.later(i*a['hit_interval'],smack)


def dismount(sim, rider):
    old = rider.pos
    rider.mount = None
    rider.kernel_state['augment_hero'].pop('bear')
    rider.status.pop('untargetable', None)
    rider.status.pop('invulnerable', None)
    occupied = {v.pos for v in sim.units if v.alive and v is not rider}
    slots = [(r, c) for r in range(8) for c in range(7)
             if (r, c) not in occupied and (r, c) != old]
    rider.pos = min(slots, key=lambda pos: landing_key(rider.team, old, pos), default=old)
    sim.emit('move', rider, position=list(rider.pos), previous=list(old), reason='hero_dismount')


def hero_override(sim,u,hook,*args):
    from env.combat.augments import units, boost
    h=u.kernel_state.get('augment_hero')
    if not h:return False,None
    mode=h['mode'];a=h['ability']
    if hook=='modify_incoming_damage':return True,args[0]
    if hook=='on_death':return True,False
    if hook=='on_start':
        if mode=='annie':
            bear=max((v for v in units(sim,u.team)if v.cid=='DA_Tibbers19'),key=lambda v:(v.star,len(v.items),v.base_ad,v.uid),default=None)
            if bear:
                h['bear'] = bear.uid
                u.mount = bear
                u.status.update(untargetable=1000, invulnerable=1000)
        elif mode=='lillia':boost(sim,u,vamp=a['vamp'])
        elif mode=='renekton':h['waiting']=True;u.status.update(untargetable=1000,disarm=1000,root=1000);u.next_action=1000
    elif hook=='on_tick':
        if mode == 'annie' and u.mount is not None:
            if not u.mount.alive:
                dismount(sim, u)
                return True, None
            h['elapsed'] = h.get('elapsed', 0) + sim.dt
            while h['elapsed'] + 1e-8 >= 1:
                h['elapsed'] -= 1
                boost(sim, u, ap=a['ap_per_second'])
        elif mode=='renekton'and h.get('waiting'):
            h['elapsed']=h.get('elapsed',0)+sim.dt
            while h['elapsed']+1e-8>=1:h['elapsed']-=1;boost(sim,u,ad_pct=a['sunbath_ad_per_second'])
            ally=min((v for v in units(sim,u.team)if v is not u),key=lambda v:(v.hp/v.stat('max_hp'),v.uid),default=None)
            if ally is None or ally.hp/ally.stat('max_hp')<a['rescue_threshold']:
                h['waiting']=False
                for key in ('untargetable','disarm','root'):u.status.pop(key,None)
                u.next_action=sim.t
                if ally:
                    sim.shield(ally,a['shield'][u.star-1]*u.stat('ap')/100,a['shield_seconds']);relocate(sim,u,ally)
                    for v in sim.enemies_in_radius(u, a['radius']):
                        sim.damage(u, v, amount(u, 'dive_damage'), 'physical', label='ability')
        elif mode=='olaf'and h.get('axe_lock')and not h.get('axes'):
            h['axe_lock']=False;u.mana_locked_until=sim.t
    elif hook=='on_cast':cast(sim,u,args[0])
    # A hero replaces all original champion hooks, including attack passives and revives.
    return True,None


def basic_attack(sim,u,target):
    h=u.kernel_state.get('augment_hero')
    if not h or h['mode']!='olaf' or h.get('axes',0)<=0:return False
    h['axes']-=1;sim.damage(u,target,amount(u,'damage'),'physical',label='attack')
    if h['axes']==0:h['axe_lock']=False;u.mana_locked_until=sim.t
    return True


def hero_kill(sim,u,victim):
    h=u.kernel_state.get('augment_hero')
    if h:
        h['kills']+=1
        if h['mode']=='kennen':h['permanent_true_damage']+=h['ability']['true_damage_per_kill']


def cast_plan(u):
    h=u.kernel_state.get('augment_hero')
    if not h:return None
    a=h['ability']
    return {'passive_only':u.stat('max_mana')==0,'cast_seconds':a['cast_seconds'],'effect_seconds':a['effect_seconds'],
            'channel_seconds':a.get('channel_seconds',0),'mana_lock_seconds':a['mana_lock_seconds']}
