"""Kobuko: editable initial combat hypothesis, not client-certified."""
from env.combat.behavior import cast_plan, attack_plan, distance
CHAMPION_ID = 'DA_Kobuko19'
PLAN = {'cast': [{'kind': 'heal',
           'values': [42.0, 52.0, 67.0],
           'targets': 'self',
           'duration': 4,
           'scaling': 'ap',
           'enabled': True,
           'terms': [{'values': [1.0, 1.0, 1.0], 'scaling': 'hp_percent'},
                     {'values': [35.0, 45.0, 60.0], 'scaling': 'ap'}],
           'source_calculation': 'Heal'}],
 'passive': None,
 'passive_only': False,
 'cast_seconds': 0.996,
 'estimate': True,
 'limitations': ['Tooltip packet order, targeting geometry, scaling, and passives are initial '
                 'hypotheses. See agents/rules.md.'],
 'effect_seconds': 0.694,
 'mana_lock_seconds': 8,
 'source_cast_seconds': 0.996,
 'source_lock_seconds': 8,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'APHeal': [35, 35, 45, 60, 60]}

def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:sim.buff(u,'mana_regen',2)
    hype=u.champion_state.get('hyperpop_hype',0)
    strongest=max((v for v in sim.allies(u) if v.cid==u.cid),key=lambda v:(v.star,v.stat('max_hp'),v.uid),default=u)
    if u is strongest and hype:
        # Spawn health was filled before this hook. Include multipliers on the bonus.
        before = u.stat('max_hp')
        sim.buff(u, 'max_hp', .75 * hype)
        u.hp += u.stat('max_hp') - before

def on_attack(sim, u, target):
    attack_plan(sim, u, target, PLAN)

def on_cast(sim, u, target):
    for tick in range(1,9):
        sim.later(tick,lambda:_packet(sim,u,u,0) if u.alive else None)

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
