"""Ezreal's source AD/AP detonation, splash fraction and upgrade boundaries."""
import unittest
from env.combat.engine import Combat
from env.tests.test_combat import spec

class EzrealTests(unittest.TestCase):
    def fixture(self,star=1):
        s=Combat([[spec('DA_Ezreal19',star)],[spec('DA_Gnar19'),spec('DA_Renekton19',pos=[1,2]),spec('DA_Ziggs19',pos=[2,2])]],traits=False)
        u,a,b,c=s.units;u.pos=(0,0);a.pos=(3,3);b.pos=(3,4);c.pos=(3,5)
        u.stats.update(ap=100,crit=0,amp=0)
        for v in [a,b,c]:v.stats.update(max_hp=5000,armor=0,durability=0);v.hp=5000
        return s,u,a,b,c

    def test_source_terms_and_splash_across_stars_and_scaling(self):
        for star,adpct,appct in [(1,2,.3),(2,3,.45),(3,4.6,.7)]:
            for ad,ap in [(40,100),(80,200),(40,0)]:
                with self.subTest(star=star,ad=ad,ap=ap):
                    s,u,a,b,c=self.fixture(star);u.stats.update(ad=ad,ap=ap);s.invoke(u,'on_cast',a)
                    raw=adpct*100*ad/u.base_ad+appct*ap
                    self.assertAlmostEqual(5000-a.hp,raw);self.assertAlmostEqual(5000-b.hp,.33*raw);self.assertEqual(c.hp,5000)

    def test_source_upgrade_bonus_applies_to_primary_and_splash(self):
        s,u,a,b,c=self.fixture();u.champion_state['heartsteel_upgraded']=True;u.casts=1;s.invoke(u,'on_cast',a)
        self.assertAlmostEqual(a.hp,5000-230*1.25);self.assertAlmostEqual(b.hp,5000-75.9*1.25);self.assertEqual(c.hp,5000)

    def test_only_upgraded_every_third_cast_expands_radius(self):
        for upgrade,casts,hits_far in [(False,3,False),(True,2,False),(True,3,True)]:
            s,u,a,b,c=self.fixture();u.champion_state['heartsteel_upgraded']=upgrade;u.casts=casts;s.invoke(u,'on_cast',a)
            self.assertEqual(c.hp<5000,hits_far)

    def test_lethal_primary_still_explodes_on_nearby_enemy(self):
        s,u,a,b,c=self.fixture();a.hp=1;s.invoke(u,'on_cast',a)
        self.assertFalse(a.alive);self.assertAlmostEqual(b.hp,5000-75.9);self.assertEqual(c.hp,5000)

if __name__=='__main__':unittest.main()
