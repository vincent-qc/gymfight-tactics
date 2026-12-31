"""Paired starts with identical teams, equipment and RNG, with one pick changed."""
import unittest

from env.combat import augments
from env.combat.engine import Combat
from env.tests.test_team_augments import lineup, selection
from training.matchups import board


# Expected flat changes before multipliers. AD/AS fractions are relative to the
# champion's base stat. Indices identify recipients in a six-unit formation,
# so a misplaced bonus fails the check even if the team total is unchanged.
ALL = range(6)
FRONT = range(3)
BACK = range(3, 6)
FIRST = (0,)
PAIR = (0, 1)
CHANGES = {
    '18_FOURcing': ('max_hp', 120, ALL),
    '19_RareCollection': ('max_hp', 40, ALL),
    'Augment19_Heartsteel_BigSolo': ('max_hp', 112.5, FIRST),
    'Augment19_Heartsteel_SmallSquad': ('max_hp', 105, (0, 1, 3)),
    'Augment19_Manager_StakeholderMeeting': ('hp_pct', .10, FIRST),
    'Augment19_Manager_StakeholderMeetingLate': ('hp_pct', .10, FIRST),
    'BattleOfTheBands': ('ap', 18, ALL),
    'BeltOverflow': ('max_hp', 85, FIRST),
    'BodyguardTraining': ('armor', 27, ALL),
    'BoxingLessons': ('max_hp', 90, ALL),
    'BronzeForLifeI': ('amp', .025, ALL),
    'BronzeForLifeII': ('armor', 2.5, ALL),
    'BulkShipping_I': ('as', .18, FIRST),
    'BulkShipping_II': ('as', .22, FIRST),
    'BulkShipping_III': ('as', .35, FIRST),
    'CelestialBlessingI': ('vamp', .12, ALL),
    'CelestialBlessingII': ('vamp', .18, ALL),
    'CelestialBlessingIII': ('vamp', .25, ALL),
    'ComebackStory': ('max_hp', 80, ALL),
    'CookingPot': ('max_hp', 70, FIRST),
    'CritQuintessence': ('crit', .01, ALL),
    'CritQuintessencePlus': ('crit', .01, ALL),
    'CyberneticImplants_Gold': ('ad', .15, (0, 3)),
    'CyberneticUplink_Gold': ('mana_regen', 2, (0, 3)),
    'DeadlierBlades': ('ad', .01, FIRST),
    'DeadlierCaps': ('ap', 1, FIRST),
    'DemonVision19_RockAllNite': ('ap', 10, range(5)),
    'DoubleTrouble': ('armor', 30, PAIR),
    'EarlyLearnings': ('ap', (6, 12, 12, 6, 12, 6), ALL),
    'FindYourCenter': ('hp_pct', .25, FIRST),
    'Flexible': ('max_hp', 18, ALL),
    'GiantAndMighty': ('hp_pct', .10, ALL),
    'GildedSteel': ('durability', .08, range(5)),
    'GlassCannon_Gold': ('amp', .25, BACK),
    'GlassCannon_Silver': ('amp', .16, BACK),
    'GroupHugI': ('mr', 7, PAIR),
    'GroupHugII': ('mr', 10, PAIR),
    'HoldTheLine': ('ap', 33, BACK),
    'InvestmentStrategy': ('max_hp', (10, 20, 30, 40, 50, 60), ALL),
    'InvestmentStrategyI': ('max_hp', (8, 16, 24, 32, 40, 48), ALL),
    'IonicSpark19_ForeverBurningBrighter': ('ap', 6, ALL),
    'ItsMeBaby': ('amp', .15, (3,)),
    'Jazz19_DigOnThis': ('amp', .132, (0, 3, 4)),
    'JeweledLotus_I': ('crit', .15, ALL),
    'JeweledLotus_II': ('crit', .25, ALL),
    'KnowYourEnemy': ('amp', .08, ALL),
    'LateGameScaling': ('hp_pct', .12, (5,)),
    'LegionOfThrees': ('max_hp', 150, FIRST),
    'MakeshiftArmorI': ('mr', 30, (1, 2, 4, 5)),
    'MakeshiftArmorII': ('mr', 55, (1, 2, 4, 5)),
    'NoScoutNoPivot': ('ap', (1, 2, 3, 4, 5, 6), ALL),
    'PartnersUnited_I': ('armor', 3, ALL),
    'PartnersUnited_II': ('armor', 4.5, ALL),
    'PartnersUnited_III': ('armor', 7.5, ALL),
    'Pentakill19_GatheringStorm': ('max_hp', 8, (0, 1, 3, 4, 5)),
    'PlotArmor': ('armor', 10, ALL),
    'PromisedProtection': ('max_hp', 175, FIRST),
    'Retribution': ('crit', .15, FIRST),
    'SoloLeveling': ('durability', .8, FIRST),
    'SoloPlate': ('hp_pct', .17, FIRST),
    'StandUnited': ('ap', 3, ALL),
    'StrangeDuet': ('amp', .05, PAIR),
    'StrangeDuetII': ('amp', .08, PAIR),
    'StrangeDuetIII': ('amp', .14, PAIR),
    'SweetTreats': ('max_hp', 48, ALL),
    'SwordOverflow': ('as', .04, FIRST),
    'TheGoldenDragon': ('durability', .15, FIRST),
    'TonsOfStatsI': ('max_hp', 44, ALL),
    'TonsOfStatsII': ('max_hp', 88, ALL),
    'TrueDamage19_PainIntoPassion': ('max_hp', 10, range(4)),
    'TwinGuardians': ('armor', 35, PAIR),
    'URF': ('mana_regen', 3, FIRST),
    'VerticalityI': ('ap', (3, 3, 3, 5, 2, 2), ALL),
    'VerticalityII': ('ap', (6, 6, 6, 10, 4, 4), ALL),
    'VerticalityIII': ('ap', (10.5, 10.5, 10.5, 17.5, 7, 7), ALL),
    'WandOverflow': ('as', .05, FIRST),
    'WeStickTogether': ('as', .25, FIRST),
}


def compare(cid):
    allies = lineup(cid, 6, False)
    pick = selection(cid, allies, 1, 6)
    teams = [board('Jazz', size=5), allies]
    plain = Combat(teams, stage=4, seed=77)
    active = Combat(teams, stage=4, seed=77, augments=[[], [pick]])
    return plain, active


def value(unit, stat):
    if stat == 'hp_pct':
        return unit.kernel_state.get('augment_hp_multiplier', 0)
    if stat in ('ad', 'as'):
        return unit.stats[stat] / (unit.base_ad if stat == 'ad' else unit.base_as)
    return unit.stats[stat]


class AugmentDeltas(unittest.TestCase):
    def paired(self, name):
        before, after = compare('DA_' + name)
        stat, amounts, slots = CHANGES[name]
        for side in (0, 1):
            baseline, augmented = before.living(side), after.living(side)
            self.assertEqual([u.cid for u in baseline], [u.cid for u in augmented])
            for i, (a, b) in enumerate(zip(baseline, augmented)):
                expected = 0
                if side == 1 and i in slots:
                    expected = amounts[i] if isinstance(amounts, tuple) else amounts
                self.assertAlmostEqual(value(b, stat) - value(a, stat), expected, msg=(b.uid, b.cid, stat))
                if side == 1 and name.startswith('GlassCannon'):
                    self.assertAlmostEqual(b.hp / b.stat('max_hp'), .8 if i in BACK else 1)

    def test_InfinityProtection(self):
        before, after = compare('DA_InfinityProtection')
        for i, (a, b) in enumerate(zip(before.living(1), after.living(1))):
            expected = [[45, b.stat('max_hp') * .15]] if i in FRONT else []
            self.assertEqual(b.shields, a.shields + expected)

    def test_ChallengersGrace(self):
        before, after = compare('DA_ChallengersGrace')
        for a, b in zip(before.living(1), after.living(1)):
            self.assertAlmostEqual(b.stat('as') - a.stat('as'), a.base_as * .30)
            self.assertEqual(b.buffs[-1][0], 4)

    def test_MadScience(self):
        before, after = compare('DA_MadScience')
        for a, b in zip(before.living(1), after.living(1)):
            huge = b.kernel_state['augments']['DA_MadScience']['huge']
            self.assertEqual(b.stats['ap'] - a.stats['ap'], 16 if huge else 0)
            self.assertAlmostEqual(b.stats['durability'] - a.stats['durability'], 0 if huge else .11)

    def test_KDA19_RunningWild(self):
        before, after = compare('DA_KDA19_RunningWild')
        recipients = []
        for i, (a, b) in enumerate(zip(before.living(1), after.living(1))):
            if a.items != b.items:
                recipients.append(i)
                self.assertEqual(a.items, b.items[:-1])
                self.assertIn(b.items[-1], augments.recommended(b))
        self.assertEqual(recipients, [0, 3])

    def gloves(self, cid):
        before, after = compare(cid)
        holder = after.living(1)[0]
        self.assertEqual(holder.items[0], 'DA_ThiefsGloves')
        self.assertEqual(len(set(holder.items[1:])), 2)
        self.assertLessEqual(set(holder.items[1:]), set(augments.recommended(holder)))
        self.assertEqual([u.items for u in before.living(0)], [u.items for u in after.living(0)])

    def dummy(self, cid):
        before, after = compare(cid)
        self.assertEqual(len(after.living(1)), len(before.living(1)) + 1)
        dummy = after.living(1)[-1]
        self.assertEqual(dummy.cid, 'AUGMENT_TrainingDummy')
        self.assertEqual(len(set(u.pos for u in after.units)), len(after.units))
        self.assertEqual(len(dummy.items), 3 if cid in ('DA_ArmorStand', 'DA_Pinata') else 0)
        self.assertEqual(dummy.stats['ad'], 0)
        if cid == 'DA_Omelas':
            self.assertAlmostEqual(dummy.stat('durability'), .6)
        if cid == 'DA_Pinata':
            self.assertEqual(dummy.items, ['DA_Component_GiantsBelt'] * 3)


for name in CHANGES:
    setattr(AugmentDeltas, 'test_' + name, lambda self, key=name: self.paired(key))
for cid in sorted(augments.COMBAT_IDS):
    kind = augments.CATALOG[cid]['rule']['kind']
    if kind in ('dummy', 'lucky_gloves'):
        method = AugmentDeltas.dummy if kind == 'dummy' else AugmentDeltas.gloves
        setattr(AugmentDeltas, 'test_' + cid[3:], lambda self, key=cid, run=method: run(self, key))
