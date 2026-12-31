"""Chain of Blues invariants, leaving allocation, spacing and retargeting open."""
import unittest
from collections import Counter

from env.combat.engine import Combat
from env.tests.test_combat import spec


class MelMissileTests(unittest.TestCase):
    def cast(self, star=1, lethal=False):
        # Four distinct distances with the farthest unit listed first.
        sim = Combat([[spec('DA_Mel19', star)], [
            spec('DA_Taric19', pos=[r, 3]) for r in (3, 2, 1, 0)
        ]], traits=False)
        caster, far, third, second, first = sim.units
        for unit in sim.units:
            unit.next_action = 10
            unit.hp = unit.stats['max_hp'] = 100000
        if lethal:
            first.hp = 1
        sim.invoke(caster, 'on_cast', first)
        while sim.t < 3:
            sim.step()
        hits = [e for e in sim.events if e['kind'] == 'damage' and e['source'] == caster.uid]
        return hits, [first.uid, second.uid, third.uid, far.uid]

    def test_nearest_three_and_per_victim_blues(self):
        for star, count, damage in [(1, 30, 19), (2, 30, 29), (3, 60, 200)]:
            with self.subTest(star=star):
                hits, targets = self.cast(star)
                self.assertEqual(len(hits), count)
                stacks = Counter()
                for hit in hits:
                    target = hit['target']
                    self.assertAlmostEqual(hit['calculation']['raw'],
                                           damage * (1 + .05 * (stacks[target] // 3)))
                    stacks[target] += 1
                self.assertEqual(set(stacks), set(targets[:3]))

    def test_lethal_missile_cannot_keep_damaging_dead_target(self):
        hits, targets = self.cast(lethal=True)
        counts = Counter(hit['target'] for hit in hits)
        self.assertEqual(counts[targets[0]], 1)
        self.assertGreater(len(counts), 1)
        self.assertLessEqual(len(hits), 30)
