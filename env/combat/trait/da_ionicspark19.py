"""Ionic Spark: documented trait rules; unresolved parts are in audit.data.json."""
from env.combat.trait.helpers import *
TRAIT_ID = 'DA_IonicSpark19'

def apply(sim,u,member,v,counts):
    s=register(u,TRAIT_ID,member,v)
    if not member:return
    hp(sim,u,v['BonusHealth'])
    def gift():
        sim.heal(u,u.stat('max_hp')*v['LetterHealPercent']);sim.buff(u,'as',u.definition['base_stats']['attack_speed']*v['LetterASGain'])
    recur(sim,u,TRAIT_ID,v['LetterFrequency'],gift)


def fan_waves(sim, team, values):
    """19.2 waves. The 1.5s cadence is from Little Buddy Bot's trait tables.
    Ramp and stagger are estimates. Send one more fan per wave up to one
    per enemy, targeting a different surviving enemy when possible.
    """
    def wave(number):
        enemies = sim.living(1-team)
        if not enemies or not sim.living(team):
            return
        hit = set()
        def fan():
            members = [u for u in sim.living(team) if get(u, TRAIT_ID).get('member')]
            targets = [v for v in sim.living(1-team) if v.uid not in hit and
                       v.status.get('untargetable', 0) <= sim.t]
            if not targets or not members:
                return
            target = max(targets, key=lambda v: v.hp)
            hit.add(target.uid)
            with sim.rule('traits.DA_IonicSpark19.fan_wave'):
                sim.damage(members[0], target, values['WaveDamage'], 'magic',
                           proc=False, label='fan_wave', mr_ignore=values['WaveMagicResistIgnore'])
        count = min(number, len(enemies))
        fan()
        for i in range(1, count):
            sim.later(i * 1.5 / count, fan)
        sim.later(1.5, lambda: wave(number + 1))
    sim.later(1.5, lambda: wave(1))
