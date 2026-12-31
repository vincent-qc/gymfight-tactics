"""Set 19 artifact stage damage and recurring Aegis effects."""
import unittest

from env.combat import items
from env.combat.engine import Combat
from env.tests.test_combat import spec
from env.tests.test_mechanics import advance, damage

DAWN = 'DA_Artifact_AegisOfDawn'
DUSK = 'DA_Artifact_AegisOfDusk'
WITS = 'DA_Artifact_WitsEnd'


def setup(equipment, stage=2):
    sim = Combat([[spec('DA_Taric19', items=equipment)], [spec('DA_Taric19')]],
                 stage=stage, traits=False)
    u, v = sim.units
    for actor in sim.units:
        actor.next_action = 100
    u.hp -= 150
    return sim, u, v


class ArtifactStageTests(unittest.TestCase):
    def test_wits_damage_and_magic_heal_follow_stage_and_hit_scale(self):
        for stage, base in enumerate([25, 25, 45, 65, 85, 100, 100, 100], 1):
            with self.subTest(stage=stage):
                sim, u, v = setup([WITS], stage)
                v.stats['mr'] = 0
                before = u.hp
                u._item_hits = [(v, .4), (v, .4)]
                items.on_attack(sim, u, v)
                self.assertEqual(damage(sim, v, 'item'), [base * .4] * 2)
                self.assertAlmostEqual(u.hp - before, base * .8 * .25)

    def test_dawn_uses_current_armor_and_paired_interval(self):
        for equipment, interval in (([DAWN], 2.5), ([DAWN, DUSK], 1.25)):
            with self.subTest(equipment=equipment):
                sim, u, v = setup(equipment)
                armor, hp = u.stat('armor'), u.hp
                advance(sim, interval - sim.dt)
                self.assertEqual(u.hp, hp)
                advance(sim, interval)
                self.assertEqual(u.stat('armor'), armor + 3)
                self.assertAlmostEqual(u.hp - hp, .2 * (armor + 3))
                if DUSK in equipment:
                    self.assertEqual(damage(sim, v, 'item'), [.18 * u.stat('mr')])

    def test_dawn_uses_normal_healing_modifiers(self):
        sim, u, v = setup([DAWN])
        sim.cc(u, 'wound', 4, source=v, magnitude=.33)
        hp = u.hp
        advance(sim, 2.5)
        self.assertAlmostEqual(u.hp - hp, .2 * u.stat('armor') * .67)
