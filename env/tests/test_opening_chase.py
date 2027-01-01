import unittest
from env.combat.engine import Combat


class OpeningChaseTests(unittest.TestCase):
    def fight(self, champion, row, opponent=(3, 0)):
        sim = Combat([[dict(champion=champion, position=[row,0])],
                      [dict(champion='DA_Sett19', position=list(opponent))]],traits=False)
        unit, enemy = sim.units
        enemy.next_action = 1.
        return sim, unit, enemy

    def test_distant_enemy_triggers_immediate_chase(self):
        sim, unit, _ = self.fight('DA_Ziggs19', 3)
        start = unit.pos
        sim.step()
        self.assertNotEqual(unit.pos, start)

    def test_only_delays_ranged_movement_within_one_step_of_reach(self):
        sim, unit, enemy = self.fight('DA_Ziggs19', 3, (0, 2))
        start = unit.pos
        for _ in range(5):
            sim.step()
            self.assertEqual(unit.pos,start)
        sim.step()
        self.assertNotEqual(unit.pos,start)

        sim, unit, enemy = self.fight('DA_Sett19',3)
        start = unit.pos
        sim.step()
        self.assertNotEqual(unit.pos,start)

        sim, unit, enemy = self.fight('DA_Ziggs19',3)
        enemy.pos = (3,0)
        sim.step()
        self.assertGreater(unit.attack_ready_at,sim.t)
