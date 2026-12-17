"""Shared combat bank for gold-dependent effects.

Generated-gold counters retain their existing owner and end-of-combat payout;
reading the bank never pays them again. Physical coin pickup timing is still an
approximation. External sales/spending must be supplied as observed absolute
bank values, never inferred from desired simulator outcomes.
"""
import math


def amount(value, name):
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ValueError(name + ' must be a finite nonnegative number')
    return value


def generated(sim, team):
    return sum(u.items_state.get('gold_estimate', 0)
               + u.traits_state.get('gold_estimate', 0)
               + u.champion_state.get('gold_estimate', 0)
               + u.champion_state.get('gold_generated', 0)
               for u in sim.units if u.team == team)


def initialize(sim):
    sim._gold_base = [0, 0]
    sim._gold_counter_origin = [generated(sim, team) for team in (0, 1)]
    observations = [{}, {}]
    for team in (0, 1):
        banks = []
        for unit in (u for u in sim.units if u.team == team):
            if 'gold' in unit.champion_state:
                banks.append(amount(unit.champion_state['gold'], 'state.gold'))
            rows = unit.initial_state.get('gold_observations', [])
            if not isinstance(rows, list):
                raise ValueError('state.gold_observations must be a list')
            for row in rows:
                if not isinstance(row, dict) or set(row) != {'t', 'gold'}:
                    raise ValueError('Gold observations require t and gold')
                t = amount(row['t'], 'gold observation time')
                gold = amount(row['gold'], 'gold observation amount')
                if t in observations[team] and observations[team][t] != gold:
                    raise ValueError('Conflicting team gold observations')
                observations[team][t] = gold
        if banks and any(gold != banks[0] for gold in banks):
            raise ValueError('Units on the same team must agree on starting gold')
        sim._gold_base[team] = banks[0] if banks else 0
    for team in (0, 1):
        for t, gold in sorted(observations[team].items()):
            if t == 0:
                sim.set_gold(team, gold)
            else:
                with sim.rule('kernel.observed_gold'):
                    sim.later(t, lambda team=team, gold=gold: sim.set_gold(team, gold))


def current(sim, team):
    if type(team) is not int or team not in (0, 1):
        raise ValueError('Gold team must be0or1')
    return max(0, sim._gold_base[team] + generated(sim, team) - sim._gold_counter_origin[team])


def set_bank(sim, team, gold):
    current(sim, team)  # Validate the owner before mutation.
    gold = amount(gold, 'gold')
    sim._gold_base[team] = gold - generated(sim, team) + sim._gold_counter_origin[team]
    sim.emit('bank_observation', team=team, gold=gold)
