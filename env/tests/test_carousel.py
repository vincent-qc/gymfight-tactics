"""Sourced rarity layouts, user-approved uniform identities and settled carousel picks."""
from collections import Counter
import unittest
from unittest.mock import patch
from env.game.engine import Match
from env.game.state import CHAMPIONS, SOURCE_TO_ID
from env.game.loot import TABLES

class CarouselTests(unittest.TestCase):
    def force_large(self,g):
        def choose(population,*args,**kwargs):
            if isinstance(population[0],dict)and 'size'in population[0]:return [next(r for r in population if r['size']==13)]
            return [population[0]]
        g.rng.choices=choose;g.stage=3;g.round=4
    def test_published_stage_two_and_three_arrangements(self):
        data=TABLES['carousel']
        self.assertEqual(data['2']['champions'][0]['slots'][:9],[1,2,2,2,2,3,3,3,3])
        self.assertEqual(data['3']['champions'][0]['slots'][:9],[1,2,2,2,3,3,3,4,4])
        for stage,name in(('2','All Twos'),('3','All Threes')):
            self.assertEqual(next(r['weight']for r in data[stage]['champions']if r['name']==name),0)
    def test_uniform_identity_has_one_entry_per_eligible_champion(self):
        g=Match(8);cost=2;expected={cid for cid,row in CHAMPIONS.items()if row['cost']==cost and cid not in g.unlocks and g.pool.available[cid]>0}
        # Different remaining stock must not turn this into a copy-weighted shop draw.
        first=sorted(expected)[0];g.pool.available[first]=1;seen=[]
        g.rng.choice=lambda values:seen.extend(values)or values[0]
        self.assertEqual(g.pool.draw_carousel(g,cost),first)
        self.assertEqual(set(seen),expected);self.assertEqual(len(seen),len(expected));self.assertEqual(g.pool.available[first],0)
    def test_unlockables_are_excluded_even_if_everyone_unlocked_them(self):
        g=Match(8)
        for p in g.players:p.unlocked.update(g.unlocks)
        for cost in range(1,6):
            cid=g.pool.draw_carousel(g,cost);self.assertIsNotNone(cid);self.assertNotIn(cid,g.unlocks);self.assertEqual(CHAMPIONS[cid]['cost'],cost);g.pool.put(cid)
        self.assertTrue(g.pool.audit(g))
    def test_no_copy_is_invented_if_requested_rarity_is_exhausted(self):
        g=Match(8)
        for cid,row in CHAMPIONS.items():
            if row['cost']==4 and cid not in g.unlocks:g.pool.available[cid]=0
        self.assertIsNone(g.pool.draw_carousel(g,4))
    def test_depleted_carousel_never_waits_for_an_impossible_pick(self):
        for count in (0, 1, 7, 8):
            with self.subTest(available=count):
                g = Match(8)
                self.force_large(g)
                owner = g.players[-1]
                owner.augments.append('DA_HardBargain')
                owner.hp = 80
                gold = owner.gold
                draws = [g.pool.draw_carousel(g, 2) for _ in range(count)]
                with patch.object(g.pool, 'draw_carousel', side_effect=draws + [None] * (13-count)), \
                     patch.object(g, 'advance_round') as advance:
                    g.setup_carousel()
                    for index in range(min(7, count)):
                        g.apply(g.carousel_order[0], {'type': 'choose_carousel', 'index': index})
                    advance.assert_called_once_with()
                self.assertEqual(g.carousel_order, [])
                self.assertEqual(g.carousel, [])
                self.assertEqual((owner.hp, owner.gold), (86, gold + 8))
                self.assertEqual(len(owner.bench), int(count == 8))
                skipped = [e['unserved'] for e in g.events if e['kind'] == 'carousel_empty_pool']
                self.assertEqual([len(row) for row in skipped], [8 - count] if count < 8 else [])
                self.assertTrue(g.pool.audit(g))

    def test_thirteen_slots_preserve_source_cost_counts_and_pool(self):
        g=Match(8);self.force_large(g);g.setup_carousel()
        self.assertEqual(len(g.carousel),13);self.assertTrue(all(x for x in g.carousel));self.assertTrue(g.pool.audit(g))
        expected=Counter(TABLES['carousel']['3']['champions'][0]['slots'][:13]);actual=Counter(CHAMPIONS[x['champion']]['cost']for x in g.carousel)
        self.assertEqual(actual,expected)
    def test_pick_slot_twelve_returns_item_to_inventory_and_unit_to_bench(self):
        g=Match(8);self.force_large(g);g.setup_carousel();picker=g.carousel_order[0];p=g.players[picker];choice=dict(g.carousel[12]);before=list(p.items)
        g.apply(picker,{'type':'choose_carousel','index':12})
        unit=next(u for _,u in p.bench if u.champion==choice['champion']);self.assertEqual(unit.items,[]);self.assertEqual(p.items,before+[choice['item']]);self.assertIsNone(g.carousel[12]);self.assertTrue(g.pool.audit(g))
    def test_gym_observes_and_masks_thirteen_slots(self):
        from env.game.gym import TFTEnv, ACTIONS
        e=TFTEnv();e.reset(seed=8);g=e.game;self.force_large(g);g.players[0].hp=1;g.setup_carousel()
        obs=e.observe();self.assertEqual(obs['carousel'].shape,(13,2));self.assertTrue(e.observation_space.contains(obs))
        index=e.action_id({'type':'choose_carousel','index':12});self.assertTrue(obs['action_mask'][index]);self.assertEqual(ACTIONS[index]['index'],12)
    def test_all_published_item_patterns_expand_to_requested_size(self):
        from env.game.state import ITEMS
        g=Match(8)
        for stage,data in TABLES['carousel'].items():
            g.stage=int(stage)
            for row in data['items']:
                for size in data['sizes']:
                    items=g.carousel_items(size['size'],row)
                    self.assertEqual(len(items),size['size']);self.assertTrue(all(x in ITEMS for x in items),(stage,row['name']))
                    if not any(isinstance(x,str)and 'Tactician'in x for x in row['slots']):self.assertFalse(any('Tactician'in x for x in items))
                    if row['name']=='Half Full Half Comp':
                        from env.game.loot import BASIC_COMPONENTS
                        components=[x for x in items if x in BASIC_COMPONENTS];self.assertEqual(len(components),len(set(components)))
    def test_missing_tables_use_explicit_stage_rarity_fallback(self):
        g=Match(8);g.carousel_tables=lambda:None;g.stage=4;layout=g.carousel_layout()
        self.assertEqual(layout['costs'],[3]*9);self.assertEqual(layout['source'],'project_uniform_fallback')

if __name__=='__main__':unittest.main()
