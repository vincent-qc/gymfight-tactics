import unittest
from env.combat.engine import Combat


class ExecutionTests(unittest.TestCase):
    def test_limit_and_threshold(self):
        def unit(name, col):
            return dict(champion='DA_'+name+'19', position=[0,col], star=1, items=[])
        sim = Combat([[unit(n,i) for i,n in enumerate(('Yorick','Olaf','Gnar'))],
                      [unit('Sett',i) for i in range(3)]])
        source = sim.units[0]
        a,b,c = sim.living(1)
        a.hp = a.stat('max_hp')*.1 + 1
        sim.damage(source,a,1,'true',proc=False)
        self.assertTrue(a.alive)
        sim.damage(source,a,1,'true',proc=False)
        self.assertFalse(a.alive)
        ghoul = sim.units[-1]
        self.assertEqual((ghoul.cid,ghoul.pos,ghoul.uid),('PentakillGhoul',a.pos,'trait:0:DA_Pentakill19:0'))
        sim.damage(source,b,9999,'true')
        c.hp = 20
        sim.damage(source,c,1,'true')
        self.assertTrue(c.alive)
        self.assertEqual(len(sim.units),8)
        self.assertEqual(ghoul.items,[])
        sim.run()
