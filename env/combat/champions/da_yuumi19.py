"""Yuumi: source equations and explicit local combat behavior. See audit_second.data.json."""
from env.combat.trait.da_encore19 import projectile_amounts
from env.combat.patch19_2 import apply_spell
from env.combat.engine import distance, neighbors
CHAMPION_ID = 'DA_Yuumi19'
PLAN = {'cast': [],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1,
 'effect_seconds': 0.365,
 'source_lock_seconds': 1,
 'estimate': True,
 'limitations': ['Transfer recipient estimated by caster proximity',
                 'MRreductionperdisc interpretedstacking; exactdiscdamagewhileattached '
                 'ambiguousvariableDoTnameversustext'],
 'mana_lock_seconds': 1,
 'source_cast_seconds': 1,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'DoTDamageAP': [195, 195, 295, 1500, 1500]}
apply_spell(CHAMPION_ID, SOURCE_VARIABLES, PLAN)
BASE_STATS_OVERRIDES = {}
SOURCE_DESCRIPTION = "Throw a spinning disc that deals <magicDamage>@DoTDamageAP@&nbsp;(%i:scaleAP%)</magicDamage> magic damage and stacks on the target's head, reducing their Magic Resist by 1 every second.\n\nWhen they have 4 discs, the stack topples over, dealing 40% of the stacked discs' total damage to the target and another 40% split among 4 nearby enemies.\n\nIf an enemy dies with a disc, it passes to another enemy."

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

# The pinned 19.1 units export and TFT Codex agree on five, while the
# TFTraits description above says four. Keep timing and effect sources distinct.
TOPPLE_COUNT = 5


def _attach(sim, u, target, incoming):
    discs = u.champion_state.setdefault('discs:' + target.uid, [])
    discs.extend(incoming)
    while target.alive and len(discs) >= TOPPLE_COUNT:
        total = sum(discs[:TOPPLE_COUNT])
        del discs[:TOPPLE_COUNT]
        sim.damage(u, target, .45 * total, 'magic')
        choices = [v for v in sim.nearest(u) if v is not target]
        choices.sort(key=lambda v: distance(v.pos, target.pos))
        for v in choices[:4]:
            sim.damage(u, v, .45 * total / min(4, len(choices)), 'magic')


def on_cast(sim, u, target):
    for raw in projectile_amounts(u, _ap(u, 'DoTDamageAP')):
        if target.alive:
            sim.damage(u, target, raw, 'magic')
        recipient = target if target.alive else next(iter(sim.nearest(u)), None)
        if recipient:
            _attach(sim, u, recipient, [raw])


def on_enemy_death(sim, u, victim):
    discs = u.champion_state.pop('discs:' + victim.uid, [])
    if discs:
        choices = sim.nearest(u)
        if choices:
            _attach(sim, u, choices[0], discs)


def on_attack(sim, u, target):
    pass


def on_tick(sim, u, dt):
    if _period(u, 'disc_mr', 1, dt):
        for v in sim.enemies(u):
            count = len(u.champion_state.get('discs:' + v.uid, []))
            if count:
                sim.buff(v, 'mr', -count)


def modify_incoming_damage(sim,u,amount):
    return amount

def on_death(sim,u):
    return False

def on_kill(sim,u,target):
    pass
