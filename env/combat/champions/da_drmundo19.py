"""Dr. Mundo: editable initial combat hypothesis, not client-certified."""
from env.combat.patch19_2 import apply_spell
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
apply_spell(CHAMPION_ID, SOURCE_VARIABLES, PLAN)

def _pumped_up(sim, u):
    # Buff the unmultiplied pool so item and trait HP multipliers apply once.
    previous = u.champion_state.get('pumped_bonus', 0)
    pool = u.stats['max_hp'] + sum(b[2] for b in u.buffs if b[1] == 'max_hp')
    before = u.stat('max_hp')
    unbuffed = pool - previous
    pumped = pool > 0 and before * unbuffed / pool >= 3000
    bonus = unbuffed * SOURCE_VARIABLES['PumpedUpPercentHealthGain'][u.star] / 100 if pumped else 0
    u.champion_state['pumped'] = pumped
    if abs(bonus - previous) > 1e-8:
        sim.buff(u, 'max_hp', bonus - previous)
        u.champion_state['pumped_bonus'] = bonus
        u.hp = min(u.stat('max_hp'), u.hp + max(0, u.stat('max_hp') - before))


def on_start(sim, u):
    if 'Caster' in u.definition['role_source']:
        sim.buff(u, 'mana_regen', 2)
    _pumped_up(sim, u)


def on_attack(sim, u, target):
    if u.champion_state.get('pumped'):
        percent = SOURCE_VARIABLES['PumpedUpDamagePercentHealth'][u.star]
        raw = SOURCE_VARIABLES['PumpedUpFlatDamage'][u.star] + u.stat('max_hp') * percent / 100
        sim.damage(u, target, raw, 'magic', label='passive')


def on_cast(sim, u, target):
    from math import ceil
    duration = SOURCE_VARIABLES['Duration'][u.star]
    radius = SOURCE_VARIABLES['AOEHexRadius'][u.star]
    _packet(sim, u, u, 0, .4)
    # Prorate the final partial second at three stars.
    for tick in range(ceil(duration)):
        def pulse(seconds=min(1, duration - tick)):
            if not u.alive:
                return
            _packet(sim, u, u, 0, .6 * seconds / duration)
            for v in sim.enemies(u):
                if distance(u.pos, v.pos) <= radius:
                    _packet(sim, u, v, 1, seconds)
        sim.later(min(tick + 1, duration), pulse)


def on_tick(sim, u, dt):
    _pumped_up(sim, u)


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
