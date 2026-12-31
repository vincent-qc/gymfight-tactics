"""Item damage crosses the normal mitigation, shield and reward boundaries."""
from functools import partialmethod
import unittest

from env.combat import items
from env.tests.test_artifact_dynamics import duel
from env.tests.test_artifact_edges import IDS, MAGE, TANK, advance
from env.tests.test_combat import spec


PROCS = ('AegisOfDusk', 'HellfireHatchet', 'HorizonFocus', 'LichBane',
         'LudensTempest', 'StatikkShiv', 'TitanicHydra', 'VoidGauntlet', 'WitsEnd')
# Extra gear on the source and victim respectively.
CASES = {
    'shield_break': ([], []),
    'shield_only_mail': ([], ['MogulsMail']),
    'idol_conversion': ([], ['ForbiddenIdol']),
    'titans_cap': ([], ['TitansResolve']),
    'stasis': ([], ['ZhonyasParadox']),
    'lifeline': ([], ['Bloodthirster']),
    'vow': ([], ['ProtectorsVow']),
    'cleanse': ([], ['EdgeOfNight']),
    'debt': ([], ['DeathsDefiance']),
    'heart_high': ([], ['SteadfastHeart']),
    'heart_boundary': ([], ['SteadfastHeart']),
    'tank_amp': (['GiantSlayer'], []),
    'no_retaliation': ([], ['BrambleVest']),
    'no_execute': (['GoldCollector'], []),
    'jewel': (['BlightingJewel'], []),
    'ally_heal': (['HextechGunblade'], []),
    'no_burn': (['Morellonomicon', 'RedBuff'], []),
    'no_spell_crit': (['JeweledGauntlet'], []),
    'assist': ([], []),
    'idle': ([], []),
    'penetration': ([], []),
    'no_debuff': (['LastWhisper', 'VoidStaff'], []),
}


def gear(names):
    return [IDS.get(name, 'DA_' + name) for name in names]


def trigger(sim, u, v, proc, sacrifice):
    if proc == 'AegisOfDusk':
        advance(sim, 2.5)
    elif proc == 'HorizonFocus':
        sim.cc(v, 'stun', 1, u)
    elif proc == 'VoidGauntlet':
        sim.die(u, v)
    elif proc == 'LudensTempest':
        sim.die(sacrifice, u)
    else:
        if proc == 'LichBane':
            items.on_cast(sim, u)
        u.attacks = 3
        items.on_attack(sim, u, v)


class ArtifactProcs(unittest.TestCase):
    def check_proc(self, proc, case):
        extra, defense = CASES[case]
        rewards = ['SeekersArmguard', 'RapidFireCannon'] if case in ('assist', 'idle') else []
        right = [spec(TANK, 2, gear(defense))]
        if proc == 'LudensTempest':
            right.append(spec(MAGE, pos=[2, 1]))
        sim, u, ally, v, *others = duel(
            [spec(MAGE, 2, gear([proc] + extra)), spec(MAGE, 2, gear(rewards), [3, 0])],
            right)
        u.pos, v.pos = (3, 2), (3, 3)
        if case == 'no_retaliation':
            # Void Gauntlet's wearer dies before impact. Keep a living
            # neighbor inside Bramble Vest's range to expose stray procs.
            ally.pos = (3, 4)
        maximum = v.stat('max_hp')
        if case == 'assist':
            sim.damage(ally, v, 1, 'true')
        if case in ('assist', 'idle'):
            v.hp = 1
        if case == 'shield_break':
            sim.shield(v, 1000, 10)
            sim.shield(v, 5, 5)
        if case == 'shield_only_mail':
            sim.shield(v, 1000, 10)
        if case == 'idol_conversion':
            sim.shield(v, 20, 10)
        if case == 'titans_cap':
            for _ in range(24):
                sim.damage(ally, v, 1, 'true')
        if case in ('stasis', 'lifeline', 'vow', 'cleanse'):
            v.hp = maximum * (.5 if case == 'lifeline' else .4) + 1
        if case == 'cleanse':
            sim.cc(v, 'wound', 10)
        if case == 'heart_boundary':
            v.hp = maximum / 2
        if case == 'ally_heal':
            ally.hp = 1
        if case == 'no_spell_crit':
            sim.buff(u, 'crit', 1)
        physical = proc in ('TitanicHydra', 'HellfireHatchet')
        if case == 'penetration':
            sim.cc(v, 'sunder' if physical else 'shred', 10)
        armor, mr, ap = v.stat('armor'), v.stat('mr'), v.stat('ap')
        assist_ap, reach = ally.stat('ap'), ally.stat('range')
        hp = v.hp
        raw = {
            'HorizonFocus': .3 * v.stat('max_hp'),
            'AegisOfDusk': .18 * (u.stat('mr') + 3),
            'VoidGauntlet': .3 * u.stat('max_hp'),
            'LudensTempest': 130,
            'StatikkShiv': 15 + .35 * u.stat('ap'),
            'LichBane': 375,
            'WitsEnd': 65,
            'TitanicHydra': .02 * u.stat('max_hp') + .04 * u.stat('ad'),
            'HellfireHatchet': .03 * u.stat('max_hp'),
        }[proc]
        if proc == 'AegisOfDusk':
            mr -= 3
        resist = armor if physical else mr
        if case == 'penetration':
            resist *= .7
        damage = raw * (1 + u.stat('amp') + .15 * (case == 'tank_amp')) * 100 / (100 + resist)
        damage *= {'heart_high': .85, 'heart_boundary': .95, 'debt': .5}.get(case, 1)
        if case == 'no_execute':
            hp = v.hp = damage + 5
        trigger(sim, u, v, proc, others[0] if others else None)
        events = [e for e in sim.events if e['kind'] == 'damage' and e['label'] == 'item']
        self.assertEqual([(e['target'], e['damage_type']) for e in events],
                         [(v.uid, 'physical' if physical else 'magic')])
        event = events[0]
        self.assertAlmostEqual(event['calculation']['raw'], raw)
        self.assertAlmostEqual(event['calculation']['after_item_rules'], damage)
        absorbed = {'shield_break': damage, 'shield_only_mail': damage, 'idol_conversion': 10}.get(case, 0)
        self.assertEqual(event['shield_damage'], round(absorbed, 4))
        remaining = max(0, hp - (damage - absorbed))
        if case == 'shield_break':
            # The later shield was applied first, but the shorter one breaks first.
            self.assertAlmostEqual(sum(amount for expiry, amount in v.shields if expiry == 10),
                                   1005 - damage)
        elif case == 'shield_only_mail':
            self.assertAlmostEqual(v.shields[0][1], 1000 - damage)
            self.assertEqual((v.stat('armor'), v.stat('mr')), (armor + 1, mr + 1))
            remaining += 3
        elif case == 'idol_conversion':
            self.assertEqual(v.stat('max_hp'), maximum + 10)
        elif case == 'titans_cap':
            self.assertEqual(v.stat('ap'), ap + 2)
            self.assertIn('immune', v.status)
            remaining += maximum * .15
        elif case == 'stasis':
            self.assertEqual(sim.damage(ally, v, 10, 'true'), 0)
        elif case in ('lifeline', 'vow'):
            self.assertAlmostEqual(v.shields[0][1], maximum * (.25 if case == 'lifeline' else .2))
        elif case == 'cleanse':
            self.assertNotIn('wound', v.status)
            self.assertIn('untargetable', v.status)
            remaining += (maximum - remaining) * .15
        elif case == 'debt':
            advance(sim, sim.t + .26)
            remaining -= damage / 16
        elif case == 'jewel':
            self.assertEqual(v.stat('mr'), mr if physical else mr - 2)
        elif case == 'ally_heal':
            self.assertAlmostEqual(ally.hp, 1 + .2 * damage)
        elif case == 'no_burn':
            self.assertFalse({'burn', 'wound'} & v.status.keys())
        elif case == 'no_debuff':
            self.assertFalse({'sunder', 'shred'} & v.status.keys())
        elif case == 'no_spell_crit':
            self.assertFalse(event['calculation']['critical'])
        elif case in ('assist', 'idle'):
            self.assertEqual(ally.stat('ap'), assist_ap + 20 * (case == 'assist'))
            self.assertEqual(ally.stat('range'), reach)
        self.assertAlmostEqual(v.hp, remaining)
        self.assertEqual(v.alive, remaining > 0)


for artifact in PROCS:
    for scenario in CASES:
        setattr(ArtifactProcs, f'test_{artifact}_{scenario}',
                partialmethod(ArtifactProcs.check_proc, artifact, scenario))
