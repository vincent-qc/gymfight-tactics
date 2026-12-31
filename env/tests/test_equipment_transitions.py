"""Timed inventory transitions for normal items, including archived replay inputs."""
import unittest

from env.combat.engine import Combat
from env.tests.test_combat import spec
from training.timed_items import derive

SWORD, VEST, BELT, ROD, CLOAK, BOW, GLOVE, TEAR = (
    'DA_Component_' + name for name in (
        'BFSword', 'ChainVest', 'GiantsBelt', 'NeedlesslyLargeRod',
        'NegatronCloak', 'RecurveBow', 'SparringGloves', 'TearOfTheGoddess',
    )
)

# Recipe inputs and a visible stat delta for a one-star backline Senna.
# AD and attack speed are fractions of the holder's base value.
RECIPES = {
    'AdaptiveHelm': (CLOAK, TEAR, 'mana_regen', 3),
    'ArchangelsStaff': (ROD, TEAR, 'ap', 30),
    'Bloodthirster': (SWORD, CLOAK, 'vamp', .20),
    'BlueBuff': (TEAR, TEAR, 'mana_regen', 6),
    'BrambleVest': (VEST, VEST, 'armor', 50),
    'Crownguard': (VEST, ROD, 'max_hp', 150),
    'Deathblade': (SWORD, SWORD, 'ad', .84),  # 1.60 x 1.15
    'DragonsClaw': (CLOAK, CLOAK, 'mr', 60),
    'EdgeOfNight': (SWORD, VEST, 'as', .15),
    'Evenshroud': (BELT, CLOAK, 'max_hp', 250),
    'GargoyleStoneplate': (VEST, CLOAK, 'max_hp', 100),
    'GiantSlayer': (SWORD, BOW, 'amp', .15),
    'GuinsoosRageblade': (ROD, BOW, 'as', .10),
    'HandOfJustice': (GLOVE, TEAR, 'vamp', .12),
    'HextechGunblade': (SWORD, ROD, 'vamp', .15),
    'InfinityEdge': (SWORD, GLOVE, 'crit', .35),
    'IonicSpark': (ROD, CLOAK, 'mr', 35),
    'JeweledGauntlet': (ROD, GLOVE, 'ap', 35),
    'KrakensFury': (CLOAK, BOW, 'ad', .10),
    'LastWhisper': (BOW, GLOVE, 'as', .20),
    'Morellonomicon': (BELT, ROD, 'ap', 20),
    'NashorsTooth': (BELT, BOW, 'crit', .20),
    'ProtectorsVow': (VEST, TEAR, 'mr', 25),
    'RabadonsDeathcap': (ROD, ROD, 'ap', 84),  # 160 x 1.15
    'RedBuff': (BOW, BOW, 'as', .45),
    'SpearOfShojin': (SWORD, TEAR, 'ad', .18),
    'SpiritVisage': (BELT, TEAR, 'durability', .10),
    'SteadfastHeart': (VEST, GLOVE, 'max_hp', 300),
    'SteraksGage': (SWORD, BELT, 'ad', .45),
    'StrikersFlail': (BELT, GLOVE, 'amp', .10),
    'SunfireCape': (VEST, BELT, 'max_hp', 214),  # (650 + 150) x 1.08
    'TitansResolve': (VEST, BOW, 'armor', 20),
    'VoidStaff': (BOW, TEAR, 'mana_regen', 1),
    'WarmogsArmor': (BELT, BELT, 'max_hp', 766),  # (650 + 550) x 1.18
}


def boards(loadout):
    return [[spec('DA_Senna19', items=loadout)], [spec()]]


def event(before, after):
    return dict(unit='0:0', t=.101, before=before, after=after)


def duel(before, after):
    return Combat(boards(before), traits=False, item_events=[event(before, after)])


class EquipmentTransitions(unittest.TestCase):
    def assert_same_holder(self, holder, control):
        self.assertCountEqual(holder.items, control.items)
        self.assertAlmostEqual(holder.hp, control.hp)
        for key in ('max_hp', 'ad', 'as', 'ap', 'armor', 'mr', 'mana_regen',
                    'amp', 'durability', 'vamp', 'crit'):
            self.assertAlmostEqual(holder.stat(key), control.stat(key), msg=key)

    def injured(self, item, left, right, stat, delta):
        sim = duel([], [item])
        u = sim.units[0]
        u.hp -= 75
        baseline = u.stat(stat)
        scale = {'ad': u.base_ad, 'as': u.base_as}.get(stat, 1)
        for _ in range(2):
            sim.step()
            self.assertEqual(u.items, [])
            self.assertAlmostEqual(u.stat(stat), baseline)
        sim.step()
        self.assertEqual(u.items, [item])
        self.assertAlmostEqual(u.stat(stat), baseline + scale * delta)
        self.assertAlmostEqual(u.stat('max_hp') - u.hp, 75)
        self.assertEqual([(e['t'], e['item']) for e in sim.events
                          if e['kind'] == 'item_equip'], [(.15, item)])
        if item == 'DA_Crownguard':
            # The combat-start shield has passed, but the received bonus is live.
            self.assertFalse(u.shields)
            self.assertAlmostEqual(sim.heal(u, 25), 30)
            sim.shield(u, 50)
            self.assertAlmostEqual(u.shields[-1][1], 60)

    def replace_component(self, item, left, right, stat, delta):
        craft = duel([left], [item])
        direct = duel([], [item])
        for sim in (craft, direct):
            sim.units[0].hp -= 125
            for _ in range(3):
                sim.step()
        self.assertEqual(craft.units[0].initial_items, [left])
        self.assert_same_holder(craft.units[0], direct.units[0])
        unrelated = next(c for c in (BELT, TEAR, BOW) if c not in (left, right))
        with self.assertRaisesRegex(ValueError, 'recipe components'):
            duel([unrelated], [item])

    def archived_chain(self, item, left, right, stat, delta):
        kept = 'DA_HextechGunblade' if item == 'DA_SpearOfShojin' else 'DA_SpearOfShojin'
        final = [item, kept]
        changes = [dict(event([kept], [kept, right]), t=[.03, .07], evidence=True),
                   dict(event([right, kept], final), t=[.13, .17], evidence=True)]
        original = dict(boards=boards(final), config={}, comparison={'approximate': True},
                        inventory_changes=changes, unit_map={'holder': '0:0'},
                        snapshots=[dict(t=t, units=[dict(id='holder', items=final)])
                                   for t in (0, .05, .10, .15)])
        case = derive(original)
        self.assertEqual(original['boards'][0][0]['items'], final)
        self.assertEqual(case['boards'][0][0]['items'], [kept])
        self.assertEqual([s['units'][0]['items'] for s in case['snapshots']],
                         [[kept], [kept, right], [kept, right], final])
        sim = Combat(case['boards'], traits=False, **case['config'])
        control = duel([kept], final)
        for shot in case['snapshots'][1:]:
            sim.step()
            control.step()
            self.assertEqual(sim.units[0].items, shot['units'][0]['items'])
        self.assert_same_holder(sim.units[0], control.units[0])

    def test_quicksilver_initial_immunity(self):
        sim = Combat(boards(['DA_Quicksilver']), traits=False)
        self.assertFalse(sim.cc(sim.units[0], 'stun', 1))
        self.assertNotIn('stun', sim.units[0].status)

    def test_gloves_initial_roll_survives_unrelated_event(self):
        sim = Combat(boards(['DA_ThiefsGloves']), traits=False,
                     item_events=[dict(event([], [BELT]), unit='1:0')])
        held = list(sim.units[0].items)
        self.assertEqual(len(set(held)), 3)
        for _ in range(3):
            sim.step()
        self.assertEqual(sim.units[0].items, held)
        self.assertEqual(sim.units[1].items, [BELT])

    def test_quicksilver_midfight_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Unsupported timed item: DA_Quicksilver'):
            duel([], ['DA_Quicksilver'])

    def test_gloves_midfight_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Unsupported timed item: DA_ThiefsGloves'):
            duel([], ['DA_ThiefsGloves'])

    def test_quicksilver_recipe_cannot_bypass_timing_limit(self):
        with self.assertRaisesRegex(ValueError, 'Unsupported timed item: DA_Quicksilver'):
            duel([CLOAK], ['DA_Quicksilver'])

    def test_gloves_recipe_cannot_bypass_timing_limit(self):
        with self.assertRaisesRegex(ValueError, 'Unsupported timed item: DA_ThiefsGloves'):
            duel([GLOVE], ['DA_ThiefsGloves'])


def register(scenario, name, recipe):
    def test(self):
        scenario(self, 'DA_' + name, *recipe)
    test.__name__ = f'test_{scenario.__name__}_{name}'
    setattr(EquipmentTransitions, test.__name__, test)


for scenario in (EquipmentTransitions.injured, EquipmentTransitions.replace_component,
                 EquipmentTransitions.archived_chain):
    for name, recipe in RECIPES.items():
        register(scenario, name, recipe)
