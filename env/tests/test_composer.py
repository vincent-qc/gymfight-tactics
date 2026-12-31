"""Mystical Instruments are shop purchases, never combatants."""
import unittest

from env.combat.engine import Combat
from env.game.engine import Match
from env.game.gym import TFTEnv
from env.game.state import IllegalAction
from env.tests.test_combat import spec
from training.matchups import board


class ComposerTests(unittest.TestCase):
    def test_shop_purchase_lock_and_unlock_queue(self):
        env = TFTEnv()
        env.reset(seed=7)
        game = env.game
        p = game.players[0]
        p.level, p.gold = 9, 80
        unit = game.acquire(p, 'DA_Malzahar19')
        game.move_piece(p, p.slots.index(unit), 22)
        before = list(p.units)
        for _ in range(200):
            game.pool.refresh(game, p, force=True)
            offer = p.progress.get('instrument_offer')
            if not offer:
                continue
            p.locked = True
            game.pool.refresh(game, p)
            self.assertEqual(p.progress['instrument_offer'], offer)
            action = {'type': 'buy', 'index': offer['slot']}
            gold, p.gold = p.gold, offer['cost'] - 1
            self.assertFalse(env.action_masks()[env.action_id(action)])
            with self.assertRaises(IllegalAction):
                game.apply(0, action)
            p.gold = gold
            self.assertTrue(env.action_masks()[env.action_id(action)])
            game.apply(0, action)
            self.assertFalse(env.action_masks()[env.action_id(action)])
            self.assertEqual(p.units, before)
            self.assertTrue(game.pool.audit(game))
            if p.progress['ensemble_members'] == 5:
                break
        self.assertEqual(sorted(p.progress['instrument_rarities']), [1, 2, 3, 4, 5])
        self.assertEqual(p.gold, 65)
        self.assertNotIn('DA_BaronNashor19', p.unlocked)
        self.assertEqual(game.combat_board(p)[1]['state']['ensemble_members'], 5)
        p.progress['malzahar_damage'] = 60000
        game.check_unlocks(p)
        game.pool.refresh(game, p, force=True)
        self.assertEqual(p.shop[4], 'DA_BaronNashor19')
        self.assertNotIn('instrument_offer', p.progress)
        self.assertTrue(game.pool.audit(game))

    def test_only_strongest_composer_credits_damage_and_both_requirements_apply(self):
        game = Match(7)
        p = game.players[0]
        p.level = 7
        for slot, star in ((22, 1), (26, 2)):
            unit = game.acquire(p, 'DA_Malzahar19', star)
            game.move_piece(p, p.slots.index(unit), slot)
        p.progress.update(ensemble_members=4, malzahar_damage=59980)
        sim = Combat([[spec()], game.combat_board(p)])
        enemy, _, weak, strong = sim.units
        sim.damage(weak, enemy, 50, 'true')
        sim.damage(strong, enemy, 20, 'true')
        sim.execute(enemy, weak)
        sim.execute(enemy, strong)
        sim.execute(enemy, sim.units[1])
        game.consume_combat(p, sim.run(), 1)
        self.assertEqual(p.progress['malzahar_damage'], 60000)
        game.check_unlocks(p)
        self.assertNotIn('DA_BaronNashor19', p.unlocked)

    def test_team_ap_scales_once_including_duplicate_composers(self):
        for n in range(6):
            with self.subTest(instruments=n):
                team = board('Prodigy', size=6)
                team[-1]['champion'] = 'Malzahar'
                teams = [team, board('Jazz', size=6)]
                if n % 2:
                    teams.reverse()
                side = n % 2
                base = Combat(teams)
                for unit in team:
                    if unit['champion'] == 'Malzahar':
                        unit['state'] = {'ensemble_members': n}
                sim = Combat(teams)
                self.assertEqual(sim.active_traits[side]['DA_Malzahar19_UniqueTrait']['count'], 1)
                for old, new in zip(base.living(side), sim.living(side), strict=True):
                    gain = n * (6 if new.cid == 'DA_Malzahar19' else 3)
                    self.assertAlmostEqual(new.stat('ap') - old.stat('ap'), gain)
                self.assertNotIn('DA_MysticInstrument19', sim.active_traits[side])
                self.assertFalse(sim.run()['truncated'])

    def test_invalid_instrument_counts(self):
        for counts in ((-1, -1), (6, 6), (True, True), (1, 2)):
            team = [dict(spec('DA_Malzahar19', pos=[3, i]), state={'ensemble_members': n})
                    for i, n in enumerate(counts)]
            with self.assertRaisesRegex(ValueError, 'ensemble_members'):
                Combat([team, [spec()]])
