import unittest
from env.combat.engine import Combat


class PathTests(unittest.TestCase):
    def test_shortest_path_tie_and_blocker(self):
        def unit(row, col):
            return dict(champion='DA_Sett19', position=[row,col], star=1, items=[])
        for blockers, expected in [([], (3,3)), ([unit(0,3)], (2,3))]:
            sim = Combat([[unit(1,2), *blockers], [unit(0,2)]], traits=False)
            actor, target = sim.units[0], sim.units[-1]
            sim.move(actor,target)
            self.assertEqual(actor.pos,expected)
