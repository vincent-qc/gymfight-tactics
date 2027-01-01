"""Bard: editable initial combat hypothesis, not client-certified."""
from env.combat.champions import on_start, modify_incoming_damage, on_death, on_kill
from env.combat.behavior import attack_plan
from env.combat import overtime
from env.combat.patch19_2 import apply_spell
from env.lib.hex import distance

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
 'wave_seconds_per_hex': 0.16666666666666666,
 'estimate': True,
 'limitations': ['The wave approximates travel at six hexes per second. Its width and '
                 'individual meep hits are unresolved.'],
 'mana_lock_seconds': 1.096,
 'source_cast_seconds': 1.096,
 'source_lock_seconds': 1.096,
 'channel_seconds': 0,
 'timing_status': 'accepted_tftraits_reference'}
SOURCE_VARIABLES = {'MeepsDamage': [265, 265, 400, 690, 690]}
apply_spell(CHAMPION_ID, SOURCE_VARIABLES, PLAN)

def on_attack(sim, u, target):
    attack_plan(sim, u, target, PLAN)
    if u.items_state.get('bard_horn'):
        bonus = u.initial_state.get('bard_horn_bonus_mana_per_attack', SOURCE_VARIABLES['ManaPerAttack'][u.star])
        sim.gain_mana(u, bonus, reason='bard_horn')

def on_cast(sim, u, target):
    if u.items_state.get('bard_horn'):
        u.champion_state['economy_casts']=u.champion_state.get('economy_casts',0)+1
        sim.emit('economy_cast', u, item='DA_Bard19_UniqueItem', xp=SOURCE_VARIABLES['MeepXP'][u.star])
        if sim.t >= overtime.START:
            u.items_state['bard_horn']=False
            sim.buff(u,'max_mana',-130)
        return
    # The cast effect marks first contact. Freeze distances before any hit can move a unit.
    wave = [(v, distance(u.pos, v.pos)) for v in sim.nearest(u)]
    if not wave:
        return
    front = wave[0][1]
    interval = sim.domain.get('wave_seconds_per_hex', {}).get(u.cid, PLAN['wave_seconds_per_hex'])
    for i, (victim, ring) in enumerate(wave):
        delay = (ring - front) * interval

        def hit(v=victim, scale=max(.25, .7 ** i)):
            if v.alive:
                _packet(sim, u, v, 0, scale)

        if delay:
            sim.later(delay, hit)
        else:
            hit()

def on_tick(sim, u, dt):
    second = int(sim.t)
    if u.champion_state.get('last_second', -1) == second:
        return
    u.champion_state['last_second'] = second


BASE_STATS_OVERRIDES = {}

def _packet(sim, u, target, index, multiplier=1):
    from env.combat.behavior import value
    op = PLAN['cast'][index]
    n = value(u, op) * multiplier
    if op['kind'] == 'heal': return sim.heal(target, n, u)
    if op['kind'] == 'shield': return sim.shield(target, n, op.get('duration', 4))
    return sim.damage(u, target, n, op['kind'])
