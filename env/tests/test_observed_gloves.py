import unittest
from env.combat.engine import Combat
from env.combat.items import base_stats


class ObservedGlovesTests(unittest.TestCase):
    def unit(self, items):
        sim = Combat([[dict(champion='DA_Lillia19', position=[0,3], items=items)],
                      [dict(champion='DA_Sett19', position=[0,3])]], traits=False)
        return sim.units[0]

    def test_visible_roll_is_applied_once(self):
        belt, qss = 'DA_Component_GiantsBelt', 'DA_Quicksilver'
        for glove in ('DA_ThiefsGloves', 'DA_ThiefsGlovesRadiant'):
            for items in ([glove,belt,qss], [belt,qss,glove]):
                u = self.unit(items)
                self.assertEqual(u.items,items)
                self.assertEqual(u.stat('max_hp'),u.base_hp+sum(base_stats(i).get('max_hp',0) for i in items))

    def test_unobserved_roll_still_generates_two(self):
        for glove in ('DA_ThiefsGloves','DA_ThiefsGlovesRadiant'):
            self.assertEqual(len(self.unit([glove]).items),3)
