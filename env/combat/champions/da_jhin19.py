"""Jhin: editable initial combat hypothesis, not client-certified."""
from env.combat.behavior import cast_plan, attack_plan, distance
CHAMPION_ID = 'DA_Jhin19'
PLAN = {'cast': [],
 'passive': {'every': 4,
             'kind': 'physical',
             'values': [94, 141, 848],
             'scaling': 'ad_ratio',
             'enabled': True},
 'passive_only': True,
 'cast_seconds': 0.836,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'mana_lock_seconds': 0.836,
 'source_cast_seconds': 0.836,
 'source_lock_seconds': 0.836,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'ViolinDamageAD': [25, 25, 38, 124, 124],
 '4thShotDamageAD': [80, 80, 120, 744, 744],
 '4thShotDamageAP': [14, 14, 21, 104, 104]}

def on_start(sim, u):
    bonus=max(0,u.stat('as')/max(.001,u.base_as)-1)
    sim.buff(u,'ad',u.base_ad*bonus*.8)
    u.champion_state['violins']=0;u.champion_state['sequences']=0

def on_attack(sim, u, target):
    violins=u.champion_state.get('violins',0)+1;u.champion_state['violins']=violins
    for _ in range(violins):sim.damage(u,target,[25,38,124][u.star-1]*u.stat('ad')/max(1,u.base_ad),'physical',label='passive')
    sim.cc(target,'captivated',4)
    if u.attacks%4==0:
        sim.damage(u,target,[94,141,848][u.star-1]*u.stat('ad')/max(1,u.base_ad),'physical',label='passive')
        u.champion_state['sequences']=u.champion_state.get('sequences',0)+1
        if u.champion_state['sequences']<4:u.champion_state['violins']=0
        else:sim.buff(u,'range',99)

def on_cast(sim, u, target):
    cast_plan(sim, u, target, PLAN)

def on_tick(sim, u, dt):
    second = int(sim.t)
    if u.champion_state.get('last_second', -1) == second:
        return
    u.champion_state['last_second'] = second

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

def _upgraded(u):
    return bool(u.champion_state.get('heartsteel_upgraded', False))

def _active(sim, u, trait):
    return trait in getattr(sim, 'active_traits', [{}, {}])[u.team]
