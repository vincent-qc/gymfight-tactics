"""Ashe: editable initial combat hypothesis, not client-certified."""
from env.combat.behavior import cast_plan, attack_plan, distance
CHAMPION_ID = 'DA_Ashe19'
PLAN = {'cast': [{'kind': 'physical',
           'values': [35.0, 53.0, 80.0],
           'targets': 'target',
           'radius': 1,
           'hits': 18,
           'scaling': 'ad_ratio',
           'enabled': True}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.333,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'mana_lock_seconds': 0.333,
 'source_cast_seconds': 0.333,
 'source_lock_seconds': 0.333,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'ArrowDamageAD': [35, 35, 53, 80, 80]}

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    if u.champion_state.get('empowered_attacks',0)>0:
        # Riot 19.2 specifies 45% per arrow. The static export lists 40%.
        arrows = 3
        for _ in range(arrows):
            _packet(sim, u, target, 0)
        u._item_hits = ((target, .45),) * arrows
        u.champion_state['empowered_attacks']-=1
        if u.champion_state['empowered_attacks']==0:
            u.champion_state['replace_basic_attack']=False;sim.buff(u,'as',-u.champion_state.pop('attack_window_as',0))

def on_cast(sim, u, target):
    u.champion_state['empowered_attacks']=6
    u.champion_state['replace_basic_attack']=True
    bonus=u.base_as*(.30+.20*u.stat('ap')/100)
    sim.buff(u, 'as', bonus - u.champion_state.get('attack_window_as', 0))
    u.champion_state['attack_window_as'] = bonus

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
