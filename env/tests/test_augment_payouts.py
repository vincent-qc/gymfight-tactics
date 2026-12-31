"""Selection, shop and round boundary checks for 19.2 economy effects."""
import unittest
from unittest.mock import patch

from env.combat.engine import Combat
from env.game.engine import Match
from env.game.loot import BASIC_COMPONENTS
from env.game.state import Piece


class AugmentPayouts(unittest.TestCase):
    def setUp(self):
        self.game = Match(7)
        self.p = self.game.players[0]
        self.p.gold = 0
        self.p.hp = 60
        self.p.items.clear()
        self.p.choices.clear()

    def choose(self, name):
        self.p.augment_offers = ['DA_' + name]
        self.game.select_augment(self.p, 0)

    def test_deadlier_items_remember_assists_and_ignore_unequipped_killers(self):
        self.choose('DeadlierBlades')
        self.choose('DeadlierCaps')
        game, p = self.game, self.p
        p.level = 3
        for slot, champion in ((1, 'DA_Ashe19'), (5, 'DA_Lux19')):
            piece = game.acquire(p, champion)
            game.move_piece(p, p.slots.index(piece), slot)
            game.equip(p, 0, slot)

        def fight():
            return Combat([game.combat_board(game.players[1]), game.combat_board(p)],
                          traits=False, augments=[[], game.combat_augments(p, 1)])

        sim = fight()
        target, blade, killer, cap = sim.units
        ad, ap = blade.stat('ad'), cap.stat('ap')
        for holder in (blade, blade, cap):
            sim.damage(holder, target, 10, 'true')
        sim.damage(killer, target, 5000, 'true')
        game.consume_combat(p, sim.run(), 1)
        first, second = game.combat_augments(p, 1)
        self.assertEqual(first['state']['takedowns_by_unit'], {'1:0': 1, '1:1': 0, '1:2': 0})
        self.assertEqual(second['state']['takedowns_by_unit'], {'1:0': 0, '1:1': 0, '1:2': 1})
        _, blade, _, cap = fight().units
        # Both items amplify their respective stat gains by 15%.
        self.assertAlmostEqual(blade.stat('ad'), ad + .01 * blade.base_ad * 1.15)
        self.assertAlmostEqual(cap.stat('ap'), ap + 1.15)

    def test_fourcing_tracks_only_the_granted_unit(self):
        p, game = self.p, self.game
        self.choose('18_FOURcing')
        slot, granted = p.bench[0]
        self.assertEqual(granted.cost, 4)
        self.assertEqual(game.combat_augments(p, 0), [])
        p.slots[5], p.slots[slot] = granted, None
        self.assertEqual(game.combat_augments(p, 1)[0]['state']['champion_uid'], '1:1')
        game.sell(p, 5)
        game.acquire(p, granted.champion)
        self.assertEqual(game.combat_augments(p, 0), [])
        self.assertTrue(game.pool.audit(game))

    def test_fourcing_follows_merge_into_a_fielded_copy(self):
        p, game = self.p, self.game
        self.choose('18_FOURcing')
        _, granted = p.bench[0]
        other = game.acquire(p, granted.champion)
        p.slots[5], p.slots[29] = other, None
        game.acquire(p, granted.champion)
        self.assertEqual(other.star, 2)
        self.assertEqual(p.augment_state['DA_18_FOURcing']['champion_uid'], other.uid)
        self.assertEqual(game.combat_augments(p, 0)[0]['state']['champion_uid'], '0:1')
        self.assertTrue(game.pool.audit(game))

    def test_fourcing_grant_merges_without_selecting_an_older_two_star(self):
        p, game = self.p, self.game
        old = game.acquire(p, 'DA_Mel19', star=2)
        p.slots[0], p.slots[28] = old, None
        pair = game.acquire(p, 'DA_Mel19')
        game.acquire(p, 'DA_Mel19')
        with patch.object(game.rng, 'choice', return_value='DA_Mel19'):
            self.choose('18_FOURcing')
        self.assertEqual(pair.star, 2)
        self.assertEqual(p.augment_state['DA_18_FOURcing']['champion_uid'], pair.uid)
        self.assertEqual(game.combat_augments(p, 0), [])
        self.assertTrue(game.pool.audit(game))

    def test_component_quest_initial_and_terminal_gold(self):
        self.choose('ComponentQuest')
        p = self.p
        self.assertEqual((p.gold, len(p.items)), (1, 1))
        self.game.after_fight_augments(p, True, pvp=False)
        self.game.after_fight_augments(p, False)
        self.assertEqual((p.gold, len(p.items)), (1, 1))
        for n in range(1, 9):
            self.game.after_fight_augments(p, True)
            self.assertEqual((p.gold, len(p.items)), (1 + int(n >= 7), min(8, n + 1)))
        self.assertCountEqual(p.items, BASIC_COMPONENTS)

    def test_upward_mobility_only_pays_for_levels(self):
        self.choose('UpwardMobility')
        self.assertEqual((self.p.free_rerolls, self.p.hp), (0, 60))
        self.assertEqual(self.game.xp_price(self.p), 3)
        self.game.on_level(self.p)
        self.assertEqual((self.p.free_rerolls, self.p.hp), (2, 62))

    def test_dance_party_grants_two_eligible_choreographers(self):
        self.choose('Choreographer19_DanceParty')
        self.assertEqual(len(self.p.bench), 2)
        for _, u in self.p.bench:
            self.assertIn('DA_Choreographer19', self.game.unit_traits(u))
            self.assertNotIn(u.champion, self.game.unlocks)
        self.assertTrue(self.game.pool.audit(self.game))

    def test_aim_high_caps_unique_purchases_and_uses_caster_pool(self):
        self.choose('19_AimHigh')
        for name in ('Garen', 'TwistedFate', 'Janna', 'Janna', 'Teemo', 'Taliyah'):
            self.game.on_buy(self.p, Piece(name, 'DA_' + name + '19'))
        self.assertEqual((self.p.gold, len(self.p.items)), (14, 2))
        self.assertLessEqual(set(self.p.items), {'DA_ArchangelsStaff', 'DA_JeweledGauntlet', 'DA_BlueBuff'})
        self.assertFalse(self.p.choices)

    def test_exclusive_customization_grants_consumables(self):
        self.choose('ExclusiveCustomization')
        self.assertEqual(self.p.consumables, {'lucky_chest': 1, 'remover': 1})
        self.assertEqual(self.p.gold, 7)
        self.assertFalse(self.p.choices)

    def test_gamble_heads_is_a_chest_tails_two_anvils(self):
        with patch.object(self.game.rng, 'random', return_value=.1):
            self.choose('GoldenGamble')
        self.assertEqual(self.p.consumables, {'radiant_lucky_chest': 1})
        self.assertFalse(self.p.choices)
        with patch.object(self.game.rng, 'random', return_value=.9):
            self.choose('GoldenGamblePlus')
        self.assertEqual(self.p.consumables, {'radiant_lucky_chest': 1})
        self.assertEqual([c['source'] for c in self.p.choices], ['completed', 'completed'])

    def test_player_round_income_skips_neutral_rounds(self):
        self.choose('Hustler')
        self.choose('LateGameScaling')
        self.p.level, self.p.xp = 7, 0
        self.assertEqual(self.p.gold, 3)
        self.game.stage, self.game.round = 3, 7
        self.game.start_round()
        self.assertEqual((self.p.gold, self.p.xp), (8, 2))
        self.game.stage, self.game.round = 4, 1
        self.game.start_round()
        self.assertEqual((self.p.gold, self.p.xp), (16, 6))

    def test_time_skip_survives_carousel_and_pays_once(self):
        g, p = self.game, self.p
        g.stage, g.round, g.round_index, g.combat_index = 2, 1, 3, 3
        p.level, p.xp = 7, 0
        self.choose('TimeSkip')
        for elapsed in (1, 2):
            g.round_index = g.combat_index = 3 + elapsed
            g.round_augments(p)
            self.assertTrue(g.shop_disabled(p))
            self.assertEqual(p.xp, 0)
        # The carousel advances round_index once without a combat or a payout.
        g.round_index, g.combat_index, g.round = 7, 6, 5
        g.round_augments(p)
        self.assertFalse(g.shop_disabled(p))
        self.assertEqual(p.xp, 32)
        g.combat_index += 1
        g.round_augments(p)
        self.assertEqual(p.xp, 32)

    def test_kingslayer_uses_pre_fight_health_on_either_side(self):
        self.choose('Kingslayer')
        self.p.gold = 0
        opponent = self.game.players[1]
        opponent.hp = 58
        before = {0: 60, 1: 61}
        replay = {'team_outcomes': ['loss', 'win'], 'snapshots': [{'units': []}]}
        with patch.object(self.game, 'trait_progression'):
            self.game.apply_outcome(self.p, replay, 1, before, opponent)
        self.assertEqual(self.p.gold, 7)  # 1 for the win and 6 from Kingslayer
