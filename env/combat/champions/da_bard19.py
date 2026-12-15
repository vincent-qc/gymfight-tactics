"""Bard: editable initial combat hypothesis, not client-certified."""
from env.combat.behavior import cast_plan, attack_plan, distance
CHAMPION_ID = 'DA_Bard19'
PLAN = {'cast': [{'kind': 'magic',
           'values': [265.0, 400.0, 690.0],
           'targets': 'target',
           'radius': 1,
           'hits': 1,
           'scaling': 'ap',
           'enabled': True}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1.096,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'mana_lock_seconds': 1.096,
 'source_cast_seconds': 1.096,
 'source_lock_seconds': 1.096,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'MeepsDamage': [265, 265, 400, 690, 690]}

def on_start(sim, u):
    # Source has no numeric Horn bonus-mana export; never replace it with invented regeneration.
    pass

def on_attack(sim, u, target):
    attack_plan(sim, u, target, PLAN)
    if u.items_state.get('bard_horn'):
        bonus=u.initial_state.get('bard_horn_bonus_mana_per_attack')
        if bonus is not None:sim.gain_mana(u,bonus,reason='bard_horn')

def on_cast(sim, u, target):
    if u.items_state.get('bard_horn'):
        u.champion_state['economy_casts']=u.champion_state.get('economy_casts',0)+1
        sim.emit('economy_cast',u,item='DA_Bard19_UniqueItem')
        if sim.t>=30:
            u.items_state['bard_horn']=False
            sim.buff(u,'max_mana',-130)
        return
    victims=sim.nearest(u)
    for i,v in enumerate(victims):_packet(sim,u,v,0,max(.25,.7**i))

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
