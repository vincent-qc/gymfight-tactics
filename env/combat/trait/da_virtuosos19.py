"""Classical uses elapsed enemy-seconds. A refresh extends the existing status."""
from env.combat.trait.helpers import get, register

TRAIT_ID = 'DA_Virtuosos19'
DEBUFFS = ('burn', 'wound', 'shred', 'sunder', 'mana_reave', 'weaken',
           'weaken_amp', 'slow', 'vulnerable')


def captivated_until(sim, victim):
    """Combine direct casts with Vladimir's passive without extending either."""
    until = victim.status.get('captivated', 0)
    providers = sim.captivators[1 - victim.team]
    if providers and any(u.alive for u in providers):
        until = max(until, max(sim.debuff_until(victim, key) for key in DEBUFFS))
        if sim.paint_vulnerability(victim):
            until = max(until, sim.max_time)
    return until


def apply(sim, u, member, v, counts):
    register(u, TRAIT_ID, member, v)
    if member:
        sim.buff(u, 'amp', v['VirtuosoDA'])


def _tier(sim, team):
    return getattr(sim, 'active_traits', ({}, {}))[team].get(TRAIT_ID, {}).get('variables')


def advance(sim, previous):
    # Integrate before processing deaths, cleanses or fresh statuses at sim.t.
    for victim in sim.units:
        until = captivated_until(sim, victim)
        if not victim.alive or until <= previous:
            continue
        team = 1 - victim.team
        before = sim.captivate_seconds[team]
        elapsed = min(sim.t, until) - previous
        state = victim.kernel_state
        state['time_captivated'] = round(state.get('time_captivated', 0) + elapsed, 8)
        after = round(before + elapsed, 8)
        sim.captivate_seconds[team] = after
        v = _tier(sim, team)
        if not v:
            continue
        ticks = int(after / v['SecondsPerDA']) - int(before / v['SecondsPerDA'])
        if ticks:
            with sim.rule('traits.DA_Virtuosos19.captivate'):
                for ally in sim.living(team):
                    if get(ally, TRAIT_ID).get('member'):
                        sim.buff(ally, 'amp', ticks * v['DAFromCaptivating'])


def reduction(sim, source):
    if captivated_until(sim, source) <= sim.t:
        return 0.
    v = _tier(sim, 1 - source.team)
    return v['CaptivateDamageReduction'] if v else 0.


def on_enemy_death(sim, victim):
    if captivated_until(sim, victim) <= sim.t:
        return
    team = 1 - victim.team
    v = _tier(sim, team)
    if not v:
        return
    members = [u for u in sim.living(team) if get(u, TRAIT_ID).get('member')]
    # Recipient priority is unspecified. Prefer the most injured member.
    members.sort(key=lambda u: (u.hp / u.stat('max_hp'), u.uid))
    for u in members[:int(v['NumVirtuososToHeal'])]:
        sim.heal(u, u.stat('max_hp') * v['VirtuosoHeal'], u)
    chance = v['PercentCaptivateToBench']
    if not chance or victim.kernel_state.get('summon') or victim.kernel_state.get('augment_dummy'):
        return
    chance = min(1., chance + sim.classical_misses[team] * v['BLPIncreasePerMiss'])
    if sim.rng.random() < chance:
        sim.classical_misses[team] = 0
        sim.emit('classical_recruit', target=victim, team=team, champion=victim.cid)
    else:
        sim.classical_misses[team] += 1
