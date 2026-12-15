"""Dr. Mundo: editable initial combat hypothesis, not client-certified."""
from env.combat.behavior import cast_plan, attack_plan, distance
CHAMPION_ID = 'DA_DrMundo19'
PLAN = {'cast': [{'kind': 'heal',
           'values': [555.0, 605.0, 4300.0],
           'targets': 'self',
           'duration': 4,
           'scaling': 'ap',
           'enabled': True,
           'terms': [{'values': [10.0, 10.0, 100.0], 'scaling': 'hp_percent'},
                     {'values': [425.0, 475.0, 3000.0], 'scaling': 'flat'}],
           'source_calculation': 'Heal'},
          {'kind': 'magic',
           'values': [25.0, 29.0, 102.0],
           'targets': 'area',
           'radius': 2,
           'hits': 1,
           'scaling': 'ap',
           'origin': 'legacy_range_based',
           'enabled': True,
           'terms': [{'values': [1.0, 1.0, 4.0], 'scaling': 'hp_percent'},
                     {'values': [12.0, 16.0, 50.0], 'scaling': 'ap'}],
           'source_calculation': 'Damage'}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.855,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'mana_lock_seconds': 5,
 'source_cast_seconds': 0.855,
 'source_lock_seconds': 5,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'PumpedUpPercentHealthGain': [25, 25, 25, 300, 300],
 'PumpedUpDamagePercentHealth': [3, 3, 3, 100, 100],
 'PumpedUpFlatDamage': [50, 50, 75, 1000, 1000],
 'PercentHealthHeal': [10, 10, 10, 100, 100],
 'FlatHealing': [425, 425, 475, 3000, 3000],
 'Duration': [5, 5, 5, 3.5, 3.5],
 'AOEDamageHealth': [1, 1, 1, 4, 4],
 'AOEDamageAP': [12, 12, 16, 50, 50],
 'AOEHexRadius': [2, 2, 2, 5, 5]}

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:sim.buff(u,'mana_regen',2)
    if u.stat('max_hp')>=3000:
        u.champion_state['pumped']=True;sim.buff(u,'max_hp',u.stat('max_hp')*.25)

def on_attack(sim, u, target):
    if u.champion_state.get('pumped'):sim.damage(u,target,[89,114,2300][u.star-1]*u.stat('ap')/100,'magic',label='passive')

def on_cast(sim, u, target):
    for tick in range(1,6):
        def pulse():
            if not u.alive:return
            _packet(sim,u,u,0,.2)
            for v in sim.enemies(u):
                if distance(u.pos,v.pos)<=2:_packet(sim,u,v,1)
        sim.later(tick,pulse)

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
