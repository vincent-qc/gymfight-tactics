import unittest
from env.combat.engine import Combat


class LucianPacketTests(unittest.TestCase):
    def test_two_physical_hits_use_independent_ad_and_ap(self):
        for star, ad_pct, ap_pct in [(1,90,8),(2,135,12),(3,205,18)]:
            for ad, ap in [(40,100),(80,100),(40,150)]:
                with self.subTest(star=star,ad=ad,ap=ap):
                    sim=Combat([[dict(champion='DA_Lucian19',star=star,position=[3,3])],
                                [dict(champion='DA_Sett19',star=3,position=[0,3])]],traits=False)
                    u,v=sim.units
                    u.stats.update(ad=ad,ap=ap,crit=0)
                    u.module.on_cast(sim,u,v)
                    hits=[e for e in sim.events if e['kind']=='damage' and e['target']==v.uid]
                    self.assertEqual([e['damage_type'] for e in hits],['physical']*2)
                    for hit in hits:
                        self.assertAlmostEqual(hit['calculation']['raw'],ad_pct*ad/u.base_ad+ap_pct*ap/100)

    def test_lateral_dash_respects_occupancy_on_both_sides(self):
        for side in (0,1):
            boards=[[dict(champion='DA_Lucian19',position=[3,0]),
                     dict(champion='DA_Sett19',position=[3,4])],
                    [dict(champion='DA_Sett19',position=[0,3])]]
            sim=Combat(boards if side==0 else boards[::-1],traits=False)
            u,ally=sim.living(side)
            u.module.on_cast(sim,u,sim.enemies(u)[0])
            self.assertEqual(u.pos,(7 if side else 0,3))
