"""Set 19.2 flurries replace one attack, including the sixth attack."""
import unittest

from env.tests.test_mechanics import attack, damage, fixture


class AsheFlurryTests(unittest.TestCase):
    def test_wits_end_scales_each_arrow_and_lulu_matches(self):
        sim, u, (v,) = fixture("Ashe", [(3, 2)])
        u.items = ["DA_Artifact_WitsEnd"]
        u.champion_state.update(lulu_onhit_until=10, lulu_onhit_value=30)
        sim.invoke(u, "on_cast", v)
        for _ in range(6):
            attack(sim, u, v)
        self.assertEqual(damage(sim, v, "item"), [11.25] * 18)
        self.assertEqual(damage(sim, v, "lulu_onhit"), [13.5] * 18)
        self.assertEqual(len(damage(sim, v, "ability")), 18)
        self.assertEqual(u.attacks, 6)
        self.assertFalse(damage(sim, v, "attack"))
        attack(sim, u, v)
        self.assertEqual(damage(sim, v, "item"), [11.25] * 18 + [25])
        self.assertEqual(len(damage(sim, v, "attack")), 1)

    def test_hydra_splash_uses_the_same_ratio_as_the_primary_target(self):
        sim, u, (v, adjacent, far) = fixture("Ashe", [(3, 2), (3, 3), (3, 5)])
        u.items = ["DA_Artifact_TitanicHydra"]
        sim.invoke(u, "on_cast", v)
        attack(sim, u, v)
        base = .02 * u.stat("max_hp") + .04 * u.stat("ad")
        for victim in (v, adjacent):
            self.assertEqual(damage(sim, victim, "item"), [.45 * base] * 3)
        self.assertEqual(damage(sim, far, "item"), [])

    def test_normal_attacks_from_ashe_and_other_units(self):
        for name in ("Ashe", "Taric"):
            sim, u, (v,) = fixture(name, [(3, 2)])
            u.items = ["DA_Artifact_WitsEnd", "DA_Artifact_TitanicHydra"]
            attack(sim, u, v)
            base = .02 * u.stat("max_hp") + .04 * u.stat("ad")
            self.assertEqual(damage(sim, v, "item"), [25, base])

    def test_graves_only_applies_items_to_bullets_that_land(self):
        for positions in ([(3, 2)], [(3, 2), (4, 2), (2, 2)]):
            sim, u, enemies = fixture("Graves", positions)
            u.items = ["DA_Artifact_WitsEnd", "DA_Artifact_HellfireHatchet"]
            sim.invoke(u, "on_cast", enemies[0])
            attack(sim, u, enemies[0])
            for victim in enemies:
                hits = len(damage(sim, victim, "ability"))
                self.assertGreater(hits, 0)
                self.assertEqual(damage(sim, victim, "item"),
                                 [10] * hits + [.03 * u.stat("max_hp") * .4] * hits)
            self.assertEqual(u.attacks, 1)

    def test_hellfire_uses_base_damage_outside_ashe_window(self):
        sim, u, (v,) = fixture("Ashe", [(3, 2)])
        u.items = ["DA_Artifact_HellfireHatchet"]
        base = .03 * u.stat("max_hp")
        attack(sim, u, v)
        sim.invoke(u, "on_cast", v)
        attack(sim, u, v)
        self.assertEqual(damage(sim, v, "item"), [base] + [base * .45] * 3)
