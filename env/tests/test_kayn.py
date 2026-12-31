"""Source Kayn equations and bounded dash/line behavior."""
import unittest
from env.combat.engine import Combat
from env.combat.behavior import value
from env.lib.hex import distance
from env.tests.test_combat import spec

class KaynTests(unittest.TestCase):
    def fixture(self, positions=((3, 3),)):
        s=Combat([[spec('DA_Kayn19')],[spec('DA_Gnar19',pos=[i,0]) for i in range(len(positions))]],traits=False)
        u=s.units[0];u.pos=(3,2);u.stats.update(ap=100,crit=0,amp=0)
        for v,p in zip(s.units[1:],positions):
            v.pos=p;v.stats.update(max_hp=5000,armor=0,mr=0,durability=0);v.hp=5000
        return s,u,s.units[1:]

    def test_rotated_dash_paths_at_edges_and_occupied_endpoints(self):
        from env.lib.hex import neighbors

        sim, u, (target,) = self.fixture()
        for row in range(8):
            for col in range(7):
                for aim in neighbors((row, col)):
                    u.team, u.pos, target.pos = 0, (row, col), aim
                    path = u.module._path(sim, u, target)
                    u.team, u.pos, target.pos = 1, (7-row, 6-col), (7-aim[0], 6-aim[1])
                    expected = tuple((7-r, 6-c) for r, c in path)
                    self.assertEqual(u.module._path(sim, u, target), expected)

    def test_separate_ad_ap_formula_across_stars(self):
        s,u,_=self.fixture()
        for star,adpart,appart in ((1,1.05,.15),(2,1.6,.25),(3,2.4,.45)):
            u.star=star
            for ad,ap in ((42,100),(100,150),(80,0)):
                u.stats.update(ad=ad,ap=ap)
                self.assertAlmostEqual(value(u,u.module.PLAN['cast'][0]),adpart*100*ad/u.base_ad+appart*ap)

    def test_dash_to_free_end_beyond_target(self):
        s,u,vs=self.fixture();s.invoke(u,'on_cast',vs[0])
        self.assertEqual(u.pos,(3,4));self.assertAlmostEqual(vs[0].hp,5000-120)

    def test_line_hits_both_enemies_without_occupying_them(self):
        s,u,vs=self.fixture(((3,3),(3,4)));s.invoke(u,'on_cast',vs[0])
        for v in vs:self.assertAlmostEqual(v.hp,5000-120)
        self.assertNotIn(u.pos,[v.pos for v in vs])

    def test_off_line_enemy_is_not_hit(self):
        s,u,vs=self.fixture(((3,3),(4,3)));s.invoke(u,'on_cast',vs[0])
        self.assertAlmostEqual(vs[0].hp,5000-120);self.assertEqual(vs[1].hp,5000)

    def test_out_of_line_range_cannot_take_spell_damage(self):
        s,u,vs=self.fixture(((3,6),));s.invoke(u,'on_cast',vs[0])
        self.assertEqual(vs[0].hp,5000);self.assertEqual(u.pos,(3,4))

    def test_untargetable_unit_is_not_hit(self):
        s,u,vs=self.fixture(((3,3),(3,4)));vs[0].status['untargetable']=10
        s.invoke(u,'on_cast',vs[0]);self.assertEqual(vs[0].hp,5000);self.assertAlmostEqual(vs[1].hp,5000-120)

    def test_shadow_assassin_bonus_uses_correct_formula_for_each_victim(self):
        s,u,vs=self.fixture(((3,3),(3,4)));u.champion_state['shadow_assassin']=True
        s.invoke(u,'on_cast',vs[0])
        for v in vs:self.assertAlmostEqual(v.hp,5000-120*1.35)

    def test_landing_stays_on_board_and_within_two_hexes(self):
        for start,target in (((0,0),(0,1)),((7,6),(7,5)),((0,6),(1,6)),((7,0),(6,0))):
            s,u,vs=self.fixture();u.pos=start;vs[0].pos=target;s.invoke(u,'on_cast',vs[0])
            self.assertTrue(0<=u.pos[0]<8 and 0<=u.pos[1]<7);self.assertLessEqual(distance(start,u.pos),2);self.assertNotEqual(u.pos,target)

if __name__=='__main__':unittest.main()
