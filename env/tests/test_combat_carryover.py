"""Permanent augment progress across the combat-to-match boundary."""
import unittest

from env.combat.engine import Combat
from env.game.engine import Match


class CombatCarryover(unittest.TestCase):
    def new_match(self):
        self.game = Match(7)
        self.player, self.enemy = self.game.players[:2]
        self.player.items.clear()
        self.player.choices.clear()

    def choose(self, cid):
        self.player.augment_offers = [cid]
        self.game.select_augment(self.player, 0)

    def combat(self, side):
        boards = [self.game.combat_board(self.enemy)]
        boards.insert(side, self.game.combat_board(self.player))
        augments = [[]]
        augments.insert(side, self.game.combat_augments(self.player, side))
        return Combat(boards, traits=False, augments=augments)

    def test_upgrade_keeps_earned_history_and_each_stat_booster(self):
        for slot in (1, 5):
            with self.subTest(replacement_slot=slot):
                self.new_match()
                p, game = self.player, self.game
                p.level = 5
                champion = p.slots[3].champion
                self.choose('DA_InvestmentStrategyI')
                self.choose('DA_NoScoutNoPivot')
                p.consumables.update(stat_ap=2, stat_armor=1)
                game.use_consumable(p, 'stat_ap', 3)
                game.use_consumable(p, 'stat_armor', 3)
                game.stage, game.round, p.gold = 2, 2, 35
                game.start_round()
                sim = self.combat(0)
                sim.execute(*sim.units)
                game.consume_combat(p, sim.run(), 0)
                copy = game.acquire(p, champion)
                game.move_piece(p, p.slots.index(copy), slot)
                game.use_consumable(p, 'stat_ap', slot)
                game.round, p.gold = 3, 10
                game.start_round()
                merged = game.acquire(p, champion)
                self.assertEqual((merged.star, merged.rounds_fought), (2, 1))
                self.assertEqual(merged.state['permanent_bonuses'], {'ap': 16, 'armor': 10, 'mr': 10})
                first, second = game.combat_augments(p, 1)
                self.assertEqual(first['state']['interest_earned'], {'1:0': 4})
                self.assertEqual(second['state']['combats_fought_by_unit'], {'1:0': 1})
                upgraded = self.combat(1).units[-1]
                self.assertEqual(upgraded.stat('ap'), 117)
                game.pool.audit(game)

    def test_takedowns_follow_the_equipped_champion_through_upgrade(self):
        for cid in ('DA_DeadlierBlades', 'DA_DeadlierCaps'):
            with self.subTest(augment=cid):
                self.new_match()
                p, game = self.player, self.game
                p.level = 4
                self.choose(cid)
                weapon = p.items[0]
                game.equip(p, 0, 3)
                sim = self.combat(0)
                sim.execute(*sim.units)
                game.consume_combat(p, sim.run(), 0)
                original = p.slots[3]
                copy = game.acquire(p, original.champion, items=['DA_WarmogsArmor'])
                game.move_piece(p, 28, 1)
                merged = game.acquire(p, original.champion)
                self.assertIs(merged, copy)
                self.assertIn(weapon, merged.items)
                self.assertEqual(game.combat_augments(p, 1)[0]['state']['takedowns_by_unit'], {'1:0': 1})
                self.assertNotIn(original.uid, p.augment_state[cid]['takedowns_by_unit'])

    def test_heart_of_steel_does_not_bank_starting_health_again(self):
        self.new_match()
        self.choose('DA_HeartOfSteel')
        self.game.equip(self.player, 0, 3)
        first = self.combat(0)
        holder, enemy = first.units
        base_hp = holder.stat('max_hp')
        while first.t < 10.1:
            first.step()
        self.assertEqual(holder.stat('max_hp'), base_hp + 18)
        first.damage(holder, enemy, 5000, 'true')
        self.game.consume_combat(self.player, first.run(), 0)

        quick = self.combat(0)
        holder, enemy = quick.units
        self.assertEqual(holder.stat('max_hp'), base_hp + 18)
        quick.damage(holder, enemy, 5000, 'true')
        self.game.consume_combat(self.player, quick.run(), 0)
        self.assertEqual(self.combat(0).units[0].stat('max_hp'), base_hp + 18)

    def test_deathbringer_reaches_two_takedowns_across_fights_on_side_one(self):
        self.new_match()
        cid = 'DA_DemonVision19_Deathbringer'
        self.choose(cid)
        slot = next(i for i, u in enumerate(self.player.slots) if u and u.champion == 'DA_Varus19')
        self.game.move_piece(self.player, slot, 3)
        for expected in (1, 2):
            sim = self.combat(1)
            enemy, varus = sim.units
            sim.damage(varus, enemy, 5000, 'true')
            self.game.consume_combat(self.player, sim.run(), 1)
            self.assertEqual(sim.augment_runtime[1][cid]['takedowns'], expected)
        self.assertEqual(self.combat(1).augment_runtime[1][cid]['takedowns'], 2)
