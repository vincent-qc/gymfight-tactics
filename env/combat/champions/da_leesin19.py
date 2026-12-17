"""Lee Sin: editable initial combat hypothesis, not client-certified."""
from env.combat.behavior import cast_plan, attack_plan, distance
CHAMPION_ID = 'DA_LeeSin19'
PLAN = {'cast': [{'kind': 'physical',
           'values': [215.0, 340.0, 10560.0],
           'targets': 'area',
           'radius': 2,
           'hits': 1,
           'scaling': 'ad_ratio',
           'terms': [{'values': [200, 320, 9900], 'scaling': 'ad_ratio'},
                     {'values': [15, 20, 660], 'scaling': 'ap'}],
           'origin': 'legacy_range_based',
           'enabled': True},
          {'kind': 'physical',
           'values': [290.25, 459.0, 14256.0],
           'targets': 'target',
           'radius': 1,
           'hits': 1,
           'scaling': 'ad_ratio',
           'enabled': True,
           'terms': [{'values': [200, 320, 9900], 'scaling': 'ad_ratio'},
                     {'values': [15, 20, 660], 'scaling': 'ap'}],
           'percent_of_total': [135, 135, 135],
           'source_calculation': 'Spin Damage'},
          {'kind': 'physical',
           'values': [483.75, 765.0, 23760.0],
           'targets': 'target',
           'radius': 1,
           'hits': 1,
           'scaling': 'ad_ratio',
           'enabled': True,
           'terms': [{'values': [200, 320, 9900], 'scaling': 'ad_ratio'},
                     {'values': [15, 20, 660], 'scaling': 'ap'}],
           'percent_of_total': [225, 225, 225],
           'source_calculation': 'Punch Damage'},
          {'kind': 'stun',
           'values': [1, 1, 1],
           'targets': 'area',
           'radius': 1,
           'scaling': 'flat',
           'origin': 'legacy_range_based',
           'enabled': True}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 1.146,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'effect_seconds': 0.382,
 'mana_lock_seconds': 1.146,
 'source_cast_seconds': 1.146,
 'source_lock_seconds': 1.146,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'SpinKnockupDuration': [1, 1, 1, 10, 10],
 'BaseComboMoves': [2, 2, 2, 99, 99],
 'SlamDamageAD': [200, 200, 320, 9900, 9900],
 'SlamDamageAP': [15, 15, 20, 660, 660]}

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)

def on_attack(sim, u, target):
    attack_plan(sim, u, target, PLAN)

def on_cast(sim, u, target):
    length=[2,2,99][u.star-1]+max(0,u.casts-1)
    for step in range(length):
        victims=sim.nearest(u)
        if not victims:break
        v=target if target.alive else victims[0];move=step%3
        if move==0:
            _packet(sim,u,v,0)
            for other in victims:
                if other is not v and distance(other.pos,v.pos)<=2:_packet(sim,u,other,0,.4)
        elif move==1:
            _packet(sim,u,v,1);sim.cc(v,'stun',SOURCE_VARIABLES['SpinKnockupDuration'][u.star])
            for other in victims:
                if other is not v and distance(other.pos,v.pos)<=1:_packet(sim,u,other,1,.5)
        else:
            marks=u.champion_state.setdefault('punched_targets',[])
            if v.uid in marks:
                from env.combat.behavior import value
                sim.damage(u,v,value(u,PLAN['cast'][2])*4,'true')
            _packet(sim,u,v,2)
            if v.uid not in marks:marks.append(v.uid)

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
