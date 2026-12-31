"""Runtime regressions for the December 18 balance overlay."""
import importlib
import unittest
from env.combat.engine import CHAMPIONS, Combat
from env.combat.patch19_2 import SPELLS
from env.tests.test_combat import spec


class PatchTests(unittest.TestCase):
    def test_active_base_stats(self):
        for name, expected in [('Varus', {'max_mana': 65}), ('Aphelios', {'attack_damage': 65}),
                               ('DrMundo', {'armor': 65, 'magic_resist': 65})]:
            actual = CHAMPIONS['DA_' + name + '19']['base_stats']
            self.assertEqual({k: actual[k] for k in expected}, expected)

    def test_midpatch_and_term_dispatch(self):
        for cid, changes in SPELLS.items():
            mod = importlib.import_module('env.combat.champions.' + CHAMPIONS[cid]['module'])
            for name, (expected, *paths) in changes.items():
                self.assertEqual(mod.SOURCE_VARIABLES[name][1:4], expected)
                for index, *term in paths:
                    packet = mod.PLAN['cast'][index]
                    if term:
                        packet = packet['terms'][term[0]]
                    self.assertEqual(packet['values'], expected)
        self.assertEqual(SPELLS['DA_Annie19']['ShieldAP'][0], [300, 350, 475])
        self.assertEqual(SPELLS['DA_Jax19']['APDamage'][0], [190, 285, 450])

    def test_ahri_foxfire_increment_and_cap(self):
        for star, after_one in enumerate((8, 8, 10), 1):
            sim = Combat([[spec('DA_19_Ahri', star)], [spec()]], traits=False)
            u, target = sim.units
            target.hp = 1e6
            sim.invoke(u, 'on_cast', target)
            self.assertEqual(u.champion_state['foxfires'], after_one)
            for _ in range(3):
                sim.invoke(u, 'on_cast', target)
            self.assertEqual(u.champion_state['foxfires'], 14)
            self.assertTrue(u.champion_state['flow'])
