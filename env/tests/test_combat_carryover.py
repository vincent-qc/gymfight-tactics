"""Permanent augment progress across the combat-to-match boundary."""
import unittest

from env.combat.engine import Combat
from env.game.engine import Match


class CombatCarryover(unittest.TestCase):
    def setUp(self):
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

    def test_heart_of_steel_does_not_bank_starting_health_again(self):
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
