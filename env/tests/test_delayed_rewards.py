"""Selection and later cashouts from the pinned 19.2 augment descriptions."""
import unittest
from unittest.mock import patch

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

    def test_warpath_counts_damage_since_selection_and_grants_one_chest(self):
        game, p = self.select('DA_Warpath', player_damage=30)
        self.assertEqual([(u.cost, u.star) for _, u in p.bench], [(2, 2)])
        p.progress['player_damage'] += 79
        game.after_fight_augments(p, won=True)
        self.assertFalse(p.choices)
        p.progress['player_damage'] += 1
        game.after_fight_augments(p, won=True)
        self.assertEqual([c['source'] for c in p.choices], ['completed', 'completed'])
        self.assertEqual(sum(u.copies for u in p.units if u.cost == 5), 3)
        self.assertEqual([u.star for u in p.units if u.cost == 4], [2])
        game.after_fight_augments(p, won=True)
        self.assertEqual(len(p.choices), 2)
        game.pool.audit(game)

    def test_dance_party_rolls_once_per_survivor_on_combat_wins(self):
        for pvp in (True, False):
            with self.subTest(pvp=pvp):
                game, p = self.select('DA_Choreographer19_DanceParty', last_survivors=2)
                for slot, unit in p.bench:
                    p.slots[slot - 28], p.slots[slot] = unit, None
                self.assertEqual(len(game.trait_units(p, 'DA_Choreographer19')), 2)
                with patch.object(game.rng, 'random', side_effect=[.349, .351]) as draw:
                    game.after_fight_augments(p, won=False, pvp=pvp)
                    draw.assert_not_called()
                    game.after_fight_augments(p, won=True, pvp=pvp)
                    self.assertEqual(draw.call_count, 2)
                    self.assertEqual(p.gold, 1)

    def test_unearthed_treasure_rolls_only_for_unique_empowered_members_in_pvp(self):
        game, p = self.select('DA_Oceansong19_EconAugment')
        game.acquire(p, 'DA_Taric19')
        positions = {'DA_Renekton19': [8], 'DA_Taric19': [9, 10], 'DA_Zoe19': [27]}
        for slot, unit in p.bench:
            p.slots[positions[unit.champion].pop()], p.slots[slot] = unit, None
        game.combat_board(p)
        self.assertTrue({8, 9, 10}.issubset(p.progress['beach_hexes']))
        self.assertNotIn(27, p.progress['beach_hexes'])
        with patch.object(game.rng, 'random', side_effect=[0, .999]) as draw:
            game.after_fight_augments(p, won=True, pvp=False)
            draw.assert_not_called()
            game.after_fight_augments(p, won=False)
            self.assertEqual(draw.call_count, 2)
            self.assertGreater(p.gold, 0)

    def test_trait_ladder_advances_once_per_player_combat_and_uses_table_breakpoints(self):
        cid = 'DA_TraitLadder'
        game, p = self.select(cid)
        state = p.augment_state[cid]
        with patch.object(game, 'active_traits', return_value=dict.fromkeys(range(3))) as active:
            game.after_fight_augments(p, won=True, pvp=False)
            self.assertEqual(p.gold, 0)
            game.after_fight_augments(p, won=False)
            active.assert_called_with(p, True)
            self.assertEqual((p.gold, p.consumables['reforger']), (1, 1))
            game.after_fight_augments(p, won=True)
            self.assertEqual((p.gold, state['target']), (4, 4))
            state['target'] = 9
            for count, target in ((9, 13), (12, 13), (13, 14), (14, 15), (15, 15)):
                active.return_value = dict.fromkeys(range(count))
                game.after_fight_augments(p, won=False)
                self.assertEqual(state['target'], target)
            self.assertEqual((p.gold, p.consumables['masterwork']), (39, 1))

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
