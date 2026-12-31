import unittest
from env.combat.engine import Combat, distance
from env.lib.hex import to_local


class TumbleTests(unittest.TestCase):
    def test_equal_safety_tumble_rotates_with_the_board(self):
        boards = [[dict(champion='DA_Vayne19', position=[3, 3])],
                  [dict(champion='DA_Sett19', position=[0, 3])]]
        landings = []
        for team in (0, 1):
            sim = Combat(boards if team == 0 else boards[::-1], traits=False)
            u = sim.units[team]
            u.module.on_cast(sim, u, sim.units[1-team])
            landings.append(to_local(team, u.pos))
        self.assertEqual(landings[0], landings[1])

    def test_backline_cast_and_hit_share_cooldown(self):
        for team in (0, 1):
            boards = [[dict(champion='DA_Vayne19', position=[3,0]),
                       dict(champion='DA_Sett19', position=[3,2])],
                      [dict(champion='DA_Sett19', position=[0,4])]]
            sim = Combat(boards[::1 if team == 0 else -1], traits=False)
            u, ally = sim.living(team)
            target = sim.enemies(u)[0]
            start = u.pos
            u.module.on_cast(sim,u,target)
            self.assertNotIn(u.pos, (start, ally.pos))
            self.assertLessEqual(distance(start,u.pos),3)
            self.assertGreater(distance(u.pos,target.pos),1)
            self.assertLessEqual(distance(u.pos,target.pos),u.stat('range'))
            landing = u.pos
            sim.t = 3.95
            u.module.on_damaged(sim,u,target,1,'attack')
            self.assertEqual(u.pos,landing)
            sim.t = 4
            u.module.on_damaged(sim,u,target,1,'attack')
            self.assertNotEqual(u.pos,landing)

    def test_packed_corner_still_grants_durability(self):
        sim = Combat([[dict(champion='DA_Vayne19' if (r,c)==(3,0) else 'DA_Sett19',
                            position=[r,c]) for r in range(4) for c in range(5)],
                      [dict(champion='DA_Sett19',position=[0,3])]],traits=False)
        u = next(v for v in sim.units if v.cid=='DA_Vayne19')
        before = u.stat('durability')
        u.module.on_cast(sim,u,sim.enemies(u)[0])
        self.assertEqual(u.pos,(0,0))
        self.assertGreater(u.stat('durability'),before)
