"""Selection and later cashouts from the pinned 19.2 augment descriptions."""
import unittest

from env.game.engine import Match


class DelayedRewards(unittest.TestCase):
    def select(self, cid, **progress):
        game = Match(7)
        game.stage, game.round = 2, 1
        p = game.players[0]
        p.gold = 0
        p.progress.update(progress)
        p.augment_offers = [cid]
        game.select_augment(p, 0)
        return game, p

    def test_swiftstriker_pays_both_rewards_once_per_threshold_after_selection(self):
        game, p = self.select('DA_Swiftstriker19_DeathByAThousandCuts', swift_attacks=300)
        self.assertEqual((p.gold, p.choices), (0, []))
        self.assertEqual((p.count('DA_Ziggs19'), p.count('DA_Yunara19')), (1, 1))
        for attacks, payouts in ((249, 0), (250, 1), (999, 1), (1000, 2), (2000, 2)):
            with self.subTest(attacks=attacks):
                p.progress['swift_attacks'] = 300 + attacks
                game.after_fight_augments(p, won=False)
                self.assertEqual(p.gold, 7 * payouts)
                self.assertEqual([c['source'] for c in p.choices], ['completed'] * payouts)

    def test_money_hungry_initial_grant_then_seven_per_stage(self):
        for cid, initial in (('DA_MoneyHungry_NotBroken', 7), ('DA_MoneyHungryPlus', 13)):
            game, p = self.select(cid)
            self.assertEqual(p.gold, initial)
            for stage in (3, 4):
                game.stage = stage
                game.round_augments(p, new_stage=True)
                game.round_augments(p, new_stage=False)
                self.assertEqual(p.gold, initial + 7 * (stage - 2))

    def test_reroll_exe_uses_hype_at_selection_and_each_new_stage(self):
        game, p = self.select('DA_Glitterbomb19_RerollExe', hype=249)
        self.assertEqual((p.free_rerolls, p.count('DA_Ziggs19')), (2, 3))
        p.progress['hype'] = 250
        game.round_augments(p)
        self.assertEqual(p.free_rerolls, 2)
        game.stage = 3
        game.round_augments(p, new_stage=True)
        self.assertEqual(p.free_rerolls, 5)
        p.progress['hype'] = 500
        game.stage = 4
        game.round_augments(p, new_stage=True)
        self.assertEqual((p.free_rerolls, p.count('DA_Ziggs19')), (9, 3))
