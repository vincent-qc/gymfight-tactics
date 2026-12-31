"""Matched ordinary and radiant team fights against an unequipped stat control."""
import unittest

from env.combat import augments, items
from env.combat.engine import Combat
from training.matchups import STAGES, board


# Three holders per role, with different opponents, sides and augment choices.
TEAMS = {
    'tank': ((6, 'Jazz', 'Galio'), (8, 'Illbeats', 'Braum'), (9, 'Beach Pop', 'Zac')),
    'fighter': ((6, 'Slayer', 'Olaf'), (8, 'Rock', 'Camille'), (9, 'True Damage', 'Yasuo')),
    'caster': ((5, 'Prodigy', 'Malzahar'), (7, 'Beach Pop', 'Syndra'), (9, 'K/DA', 'Ahri')),
    'carry': ((5, 'Hyperpop', 'Tristana'), (7, 'Heartsteel', 'Ezreal'), (9, 'Gu Feng', 'Xayah')),
}
# Pinned 19.2 opening stat deltas before multipliers. AD is relative to base AD.
FAMILIES = {
    'AdaptiveHelm': ('tank', 'mana_regen', 3, 6),
    'ArchangelsStaff': ('caster', 'ap', 30, 60),
    'Bloodthirster': ('fighter', 'vamp', .2, .4),
    'BlueBuff': ('caster', 'mana_regen', 6, 12),
    'BrambleVest': ('tank', 'armor', 50, 100),
    'Crownguard': ('tank', 'max_hp', 150, 200),
    'Deathblade': ('carry', 'ad', .6, 1),
    'DragonsClaw': ('tank', 'mr', 60, 120),
    'EdgeOfNight': ('fighter', 'armor', 20, 40),
    'Evenshroud': ('tank', 'mr', 20, 40),
    'GargoyleStoneplate': ('tank', 'max_hp', 100, 400),
    'GiantSlayer': ('carry', 'amp', .15, .3),
    'GuinsoosRageblade': ('carry', 'ap', 10, 20),
    'HandOfJustice': ('fighter', 'crit', .2, .4),
    'HextechGunblade': ('caster', 'vamp', .15, .3),
    'InfinityEdge': ('carry', 'crit', .35, .75),
    'IonicSpark': ('tank', 'mr', 35, 70),
    'JeweledGauntlet': ('caster', 'ap', 35, 75),
    'KrakensFury': ('carry', 'mr', 20, 40),
    'LastWhisper': ('carry', 'crit', .2, .4),
    'Morellonomicon': ('caster', 'ap', 20, 35),
    'NashorsTooth': ('caster', 'max_hp', 150, 300),
    'ProtectorsVow': ('tank', 'armor', 25, 50),
    'Quicksilver': ('fighter', 'mr', 20, 40),
    'RabadonsDeathcap': ('caster', 'ap', 60, 115),
    'RedBuff': ('carry', 'amp', .03, .06),
    'SpearOfShojin': ('caster', 'ap', 18, 35),
    'SpiritVisage': ('tank', 'mana_regen', 2, 4),
    'SteadfastHeart': ('tank', 'armor', 20, 40),
    'SteraksGage': ('fighter', 'max_hp', 300, 600),
    'StrikersFlail': ('carry', 'amp', .1, .2),
    'SunfireCape': ('tank', 'armor', 20, 40),
    'ThiefsGloves': ('fighter', None, None, None),
    'TitansResolve': ('fighter', 'armor', 20, 40),
    'VoidStaff': ('caster', 'ap', 35, 75),
    'WarmogsArmor': ('tank', 'max_hp', 550, 1300),
}
# Status applied on hit, followed by ordinary and radiant durations in seconds.
ON_HIT = {
    'LastWhisper': ('sunder', 3, 50),
    'VoidStaff': ('shred', 5, 60),
    'Morellonomicon': ('wound', 10, 10),
    'RedBuff': ('wound', 5, 5),
}
RADIANT = {cid.removesuffix('Radiant').rstrip('_'): cid for cid in items.RADIANT}


class TeamGearTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not set(items.COMPLETED) == {'DA_' + name for name in FAMILIES} == set(RADIANT):
            raise AssertionError('Update the ordinary and radiant item pairs')

    def check_pair(self, name, case, size, team, champion):
        side, enemy, bonus = ((0, 'True Damage', 'Boxing Lessons'),
                              (1, 'Classical', 'DA_StandUnited'),
                              (0, 'Pentakill', 'Healing Orbs'))[case]
        allies = board(team, flip=bool(side), size=size)
        slot = next(i for i, u in enumerate(allies) if u['champion'] == champion)
        boards = [allies, board(enemy, flip=not side, size=size)]
        bonuses = [[bonus], ['Group Hug']]

        def setup(gear):
            allies[slot]['items'] = gear
            sim = Combat(boards[::-1] if side else boards, stage=STAGES[size], seed=1920 + size,
                         augments=bonuses[::-1] if side else bonuses)
            return sim, list(augments.units(sim, side))[slot]

        _, control = setup([])
        normal = 'DA_' + name
        _, stat, ordinary, radiant = FAMILIES[name]
        for cid, expected in ((normal, ordinary), (RADIANT[normal], radiant)):
            with self.subTest(item=cid, size=size, holder=champion):
                sim, holder = setup([cid])
                self.assertIn(cid, holder.items)
                if name == 'ThiefsGloves':
                    pool = items.COMPLETED if cid == normal else items.RADIANT
                    rolls = set(holder.items) - {cid}
                    self.assertEqual(len(rolls), 2)
                    self.assertTrue(rolls <= set(pool))
                else:
                    delta = holder.stats.get(stat, 0) - control.stats.get(stat, 0)
                    self.assertAlmostEqual(delta, expected * holder.base_ad if stat == 'ad' else expected)
                if name in ('InfinityEdge', 'JeweledGauntlet'):
                    self.assertTrue(holder.items_state['ability_crit'])
                elif name == 'Quicksilver':
                    self.assertEqual(holder.status['immune'], 18 if cid == normal else 45)
                elif name == 'BlueBuff':
                    expected_mana = min(holder.stat('max_mana'), control.mana + (10 if cid == normal else 20))
                    self.assertAlmostEqual(holder.mana, expected_mana)
                result = sim.run()
                self.assertFalse(result['truncated'])
                self.assertGreater(holder.attacks + holder.casts, 0)
                self.assertGreater(holder.damage, 0)
                if name in ON_HIT:
                    status, short, long = ON_HIT[name]
                    durations = [e['duration'] for e in result['events'] if e['source'] == holder.uid
                                 and e['rule_id'] == f'items.{cid}.on_damage_primary'
                                 and e.get('status') == status]
                    self.assertEqual(set(durations), {short if cid == normal else long})
                if name in ('ArchangelsStaff', 'GuinsoosRageblade'):
                    t, amount = ((5, 20 if cid == normal else 40) if name == 'ArchangelsStaff'
                                 else (1, holder.base_as * (.07 if cid == normal else .16)))
                    gains = [e['value'] for e in result['events'] if e['source'] == holder.uid
                             and e['rule_id'] == f'items.{cid}.periodic' and e['t'] == t
                             and e.get('stat') == ('ap' if name == 'ArchangelsStaff' else 'as')]
                    self.assertEqual(len(gains), 1)
                    self.assertAlmostEqual(gains[0], amount)


def regression(name):
    def test(self):
        for case, lineup in enumerate(TEAMS[FAMILIES[name][0]]):
            self.check_pair(name, case, *lineup)
    return test


for family in FAMILIES:
    setattr(TeamGearTests, 'test_' + family, regression(family))
