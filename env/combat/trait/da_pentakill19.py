"""Pentakill: documented trait rules; unresolved parts are in audit.data.json."""
from env.combat.trait.helpers import *
TRAIT_ID = 'DA_Pentakill19'

def apply(sim,u,member,v,counts):
    register(u,TRAIT_ID,member,v)
    if member:sim.buff(u,'ad',u.base_ad*v['ADAP']);sim.buff(u,'ap',100*v['ADAP'])


def finish_hit(sim, source, victim):
    tier = getattr(sim, 'active_traits', ({}, {}))[source.team].get(TRAIT_ID)
    if not tier or source.team == victim.team or not victim.alive:
        return
    values = tier['variables']
    if victim.hp >= victim.stat('max_hp') * values['ExecuteThreshold']:
        return
    if not hasattr(sim, 'pentakill_used'):
        sim.pentakill_used = [0, 0]
    team = source.team
    index = sim.pentakill_used[team]
    if index >= values['NumGhouls']:
        return
    with sim.rule('traits.DA_Pentakill19.execute'):
        sim.pentakill_used[team] += 1
        sim.execute(source, victim, 'pentakill_execute')
        if victim.alive:
            sim.pentakill_used[team] -= 1
            return
        name = 'IronMaiden' if tier['tier'] >= 7 and index == 0 else 'PentakillGhoul'
        sim.summon(source, name, position=victim.pos, identity=f'trait:{team}:{TRAIT_ID}:{index}')


def mosh_pit(sim, team, values):
    """One team-wide pulse per second, independent of regular ghoul summons."""
    def pulse():
        members = [u for u in sim.living(team) if get(u, TRAIT_ID).get('member')]
        if not members or not sim.living(1-team):
            return
        # A living band member proxies the ghoul's damage attribution.
        with sim.rule('traits.DA_Pentakill19.mosh_pit'):
            for enemy in sim.living(1-team):
                sim.damage(members[0], enemy, enemy.stat('max_hp') * values['PrismaticMaxHealthDamagePerSecond'],
                           'physical', proc=False, label='mosh_pit')
            for ally in members:
                sim.heal(ally, ally.stat('max_hp') * values['PrismaticMaxHealthHealPerSecond'], ally)
            sim.later(1, pulse)
    sim.later(1, pulse)
