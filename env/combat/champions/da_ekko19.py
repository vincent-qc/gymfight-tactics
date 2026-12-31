"""Ekko: editable initial combat hypothesis, not client-certified."""
from env.combat.behavior import cast_plan, attack_plan, distance
CHAMPION_ID = 'DA_Ekko19'
PLAN = {'cast': [{'kind': 'heal',
           'values': [125.0, 150.0, 200.0],
           'targets': 'self',
           'duration': 4,
           'scaling': 'ap',
           'enabled': True},
          {'kind': 'magic',
           'values': [230.0, 345.0, 675.0],
           'targets': 'target',
           'radius': 1,
           'hits': 1,
           'scaling': 'ap',
           'enabled': True}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1.101,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'effect_seconds': 0.092,
 'mana_lock_seconds': 1.101,
 'source_cast_seconds': 1.101,
 'source_lock_seconds': 1.101,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'BaseHealAP': [125, 125, 150, 200, 200], 'BaseDamageAP': [230, 230, 345, 675, 675]}

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    attack_plan(sim, u, target, PLAN)

def on_cast(sim, u, target):
    _collect_rewind(sim,u)
    sim.heal(u,sum(r[1] for r in u.champion_state.get('rewind',[])),u);u.champion_state['rewind']=[]
    _packet(sim,u,u,0);_packet(sim,u,target,1)

def on_tick(sim, u, dt):
    _collect_rewind(sim,u)
    pending=u.champion_state.setdefault('rewind',[])
    for record in pending:
        fraction=min(1,dt/max(dt,record[0]-sim.t));heal=record[1]*fraction;record[1]-=heal;sim.heal(u,heal,u)
    u.champion_state['rewind']=[r for r in pending if r[1]>1e-8]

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

def _collect_rewind(sim,u):
    start=u.champion_state.get('rewind_event_index',0)
    pending=u.champion_state.setdefault('rewind',[])
    for event in sim.events[start:]:
        if event['kind']=='damage' and event.get('target')==u.uid:
            pending.append([event['t']+4,event['amount']*.35])
    u.champion_state['rewind_event_index']=len(sim.events)
