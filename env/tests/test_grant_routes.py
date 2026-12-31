"""Check actual reward deltas separately from catalog dispatch."""
import unittest
from env.combat.traits import CATALOG
from env.game.engine import Match
from env.game.state import CHAMPIONS, EMBLEMS, COMPLETED, COMPONENTS
from env.game.augments import SUPPORTED


class GrantRoutes(unittest.TestCase):
    def test_matching_emblem_packages_always_include_a_valid_pair(self):
        for cid, cost, star, tank in [('DA_BacklineBlueprint', 3, 1, False),
                                      ('DA_FrontlineFoundation', 1, 2, True),
                                      ('DA_StarOfTheShow', 1, 2, False)]:
            for seed in (23, 4, 7, 11, 19, 31, 44, 65):
                with self.subTest(augment=cid, seed=seed):
                    game = Match(seed)
                    p = game.players[0]
                    p.items.clear()
                    p.augment_offers = [cid]
                    game.select_augment(p, 0)
                    (_, unit), = p.bench
                    self.assertEqual((unit.cost, unit.star), (cost, star))
                    self.assertEqual('Tank' in CHAMPIONS[unit.champion]['role_source'], tank)
                    self.assertEqual(len(p.items), 1)
                    trait, = game.emblem_traits[p.items[0]]
                    self.assertIn(trait, CHAMPIONS[unit.champion]['traits'])
                    if cid != 'DA_StarOfTheShow':
                        self.assertEqual(CATALOG[trait]['category'], 'class')
                    game.pool.audit(game)

    def choose(self, name):
        m = Match(7)
        p = m.players[0]
        p.choices.clear()
        p.items.clear()
        p.gold = 0
        p.hp = 60
        p.free_rerolls = 0
        p.augment_offers = ['DA_' + name]
        self.assertIn(p.augment_offers[0], SUPPORTED)
        m.select_augment(p, 0)
        return m, p

    def test_named_grants(self):
        for name, item, count in [
            ('Retribution', 'HandOfJustice', 2), ('Royalties', 'TacticiansCrown', 1),
            ('SwordOverflow', 'Component_BFSword', 4), ('FighterApprentice', 'Component_SparringGloves', 1),
            ('RadiantRascal', 'ThiefsGlovesRadiant', 1)]:
            with self.subTest(name=name):
                self.assertEqual(self.choose(name)[1].items, ['DA_' + item] * count)

    def test_anvils_do_not_also_grant_loose_items(self):
        for name, expected in [('IronAssets',['component']), ('CaretakersFavor',[]),
                               ('LivingForge',['artifact']), ('NestingAnvils',['artifact'])]:
            with self.subTest(name=name):
                m,p = self.choose(name)
                self.assertEqual(p.items, [])
                self.assertEqual([x['source'] for x in p.choices], expected)
                if name == 'CaretakersFavor':
                    p.level = 5
                    m.on_level(p)
                    self.assertEqual([x['source'] for x in p.choices], ['component'])

    def test_non_overlapping_grants(self):
        for name in ('Epoch','EpochPlus'):
            self.assertEqual(self.choose(name)[1].free_rerolls, 3)
        self.assertEqual(self.choose('Hustler')[1].gold, 3)
        for name in ('WeStickTogether','LegionOfThrees'):
            m,p = self.choose(name)
            self.assertEqual(len(p.items), 1)
            self.assertIn(p.items[0], EMBLEMS)
            if name == 'WeStickTogether':
                self.assertIn(p.augment_state['DA_'+name]['trait'], m.emblem_traits[p.items[0]])
                self.assertEqual([x['source'] for x in p.choices], ['completed'])
        m,p = self.choose('DuoQueue')
        self.assertEqual(len(p.items), 2)
        self.assertEqual(p.items[0], p.items[1])
        self.assertEqual(sum(u.cost==5 for u in p.units), 2)

    def test_scheduled_rewards(self):
        for name,cost in [('ThreeFourTime',3),('FourFourTime',4)]:
            m,p = self.choose(name)
            self.assertEqual((p.gold, p.hp, p.free_rerolls), (cost,60+cost,cost))
            self.assertFalse(any(u.cost==cost for u in p.units))
            self.assertEqual(p.progress['scheduled'][-1]['champion_cost'], cost)
        for name,delay in [('SalvageBin',8),('SalvageBinPlus',4)]:
            m,p = self.choose(name)
            self.assertEqual(len(p.items),1)
            self.assertIn(p.items[0],COMPLETED)
            p.rounds_fought += delay
            m.after_fight_augments(p,True)
            self.assertEqual(len(p.items),2)
            self.assertIn(p.items[1],COMPONENTS)

    def test_hero_unlock_and_five_costs(self):
        m,p = self.choose('Annie19_HeroAugment')
        self.assertIn('DA_Tibbers19',p.unlocked)
        self.assertEqual(p.unlock_queue.count('DA_Tibbers19'),1)
        self.assertTrue(any(u.champion=='DA_Annie19' for u in p.units))
        self.assertEqual(sum(u.cost==5 for u in self.choose('GildedSteel')[1].units),2)

    def test_patch_192_grants_and_timing(self):
        self.assertNotIn('DA_KDA19_StarPower',SUPPORTED)
        self.assertEqual(self.choose('CognitiveOverload')[1].gold,11)
        _,p=self.choose('19_KDAPrismaticTourPlus')
        self.assertEqual((p.free_rerolls,p.consumables),(8,{'lesser_duplicator':1}))
        _,p=self.choose('19_JazzCirclet')
        self.assertIn(('DA_Lucian19',2),[(u.champion,u.star) for u in p.units])
        _,p=self.choose('19_RenegadeCrown')
        self.assertEqual(sum(u.champion=='DA_Qiyana19' for u in p.units),2)
        m,p=self.choose('TrueDamage19_PainIntoPassion')
        p.progress['true_damage_side']='B'
        m.special_after_fight(p,False,True,m.players[1])
        self.assertEqual(p.gold,0)
        m.round_augments(p)
        self.assertEqual(p.gold,3)
        m.round_augments(p)
        self.assertEqual(p.gold,3)

    def test_patch_192_crown_full_bench(self):
        m=Match(7);p=m.players[0]
        for cid in ('Jax','Garen','Bard','Lulu','Senna','Annie','Olaf','Sett','Galio'):
            if None in p.slots[28:]:m.acquire(p,'DA_'+cid+'19')
        p.augment_offers=['DA_19_ArcanistCrown']
        m.select_augment(p,0)
        self.assertTrue({'DA_Swain19','DA_Ziggs19'} <= {u.champion for _,u in p.board})
        self.assertFalse(p.overflow_units)
