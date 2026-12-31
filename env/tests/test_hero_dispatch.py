"""Verify the full roster reaches its hero-specific cast logic."""
import unittest

from env.combat import augments, heroes
from env.combat.engine import Combat
from env.tests.test_combat import spec


class HeroDispatchTests(unittest.TestCase):
    def cast(self, cid, target='DA_Alistar19', upgraded=False):
        params = augments.CATALOG[cid]['rule']['params']
        caster = spec(params['champion'])
        if upgraded:
            caster['state'] = {'heartsteel_upgraded': True}
        sim = Combat([[caster], [spec(target, 3)]], traits=False, augments=[[cid], []])
        hero, enemy = sim.units
        hero.stats['crit'] = 0
        self.assertEqual(hero.kernel_state['augment_hero']['mode'], params['mode'])
        sim.invoke(hero, 'on_cast', enemy)
        return sim, hero

    def test_catalog_covers_every_profile_and_cast_dispatches(self):
        ids = sorted(cid for cid in augments.COMBAT_IDS if augments.CATALOG[cid]['rule']['kind'] == 'hero')
        self.assertCountEqual([augments.CATALOG[cid]['rule']['params']['mode'] for cid in ids],
                              list(heroes.PROFILES))
        for cid in ids:
            with self.subTest(cid=cid):
                sim, hero = self.cast(cid)
                self.assertTrue(sim.queue or any(e['kind'] in ('damage', 'hero_axes')
                                                 and e['source'] == hero.uid for e in sim.events))

    def test_punch_line_heartsteel_bonus_only_against_tanks(self):
        for target, upgraded, bonus in [('DA_Alistar19', False, False),
                                        ('DA_Alistar19', True, True),
                                        ('DA_Ashe19', True, False)]:
            with self.subTest(target=target, upgraded=upgraded):
                sim, hero = self.cast('DA_Sett19_HeroAugment', target, upgraded)
                event = next(e for e in sim.events if e['kind'] == 'damage' and e['source'] == hero.uid)
                self.assertAlmostEqual(event['calculation']['raw'], 355 * (1.225 if bonus else 1))
