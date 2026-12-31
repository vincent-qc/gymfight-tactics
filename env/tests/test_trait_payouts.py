"""Player-combat thresholds for Hyperpop and True Damage."""
import unittest

from env.combat.engine import Combat
from env.game.engine import Match
from env.tests.test_combat import spec


class TraitPayouts(unittest.TestCase):
    def field(self, *names):
        game = Match(7)
        p = game.players[0]
        p.level = 8
        for slot, name in enumerate(names):
            piece = game.acquire(p, f'DA_{name}19')
            game.move_piece(p, p.slots.index(piece), slot)
        return game, p

    def test_hyperpop_zero_damage_does_not_unlock_next_reward(self):
        game, p = self.field('Ziggs', 'Kobuko')
        p.progress.update(hype=7, hype_level=1)
        sim = Combat([[spec()], game.combat_board(p)])
        victim, ziggs, kobuko, elise = sim.units
        sim.shield(victim, 100)
        sim.damage(ziggs, victim, 0, 'true')
        sim.damage(kobuko, victim, 10, 'true')
        sim.damage(kobuko, victim, 10, 'true')
        sim.damage(elise, victim, 10000, 'true')
        game.trait_progression(p, sim.run(), 1, True)
        # Two one-stars earn 3 each. Only Kobuko dealt damage, all to shield.
        self.assertEqual(p.progress['hype'], 14)
        self.assertEqual(p.progress['hype_level'], 1)
        self.assertNotIn('tiny_duplicator', p.consumables)

    def test_hyperpop_only_counts_assists_within_half_a_second(self):
        for delay, expected in ((.50, 15), (.55, 14)):
            with self.subTest(delay=delay):
                game, p = self.field('Ziggs', 'Kobuko')
                p.progress.update(hype=7, hype_level=1)
                sim = Combat([game.combat_board(p), [spec()]])
                ziggs, kobuko, _, victim = sim.units
                sim.damage(ziggs, victim, 1, 'true')
                sim.t = delay
                sim.damage(kobuko, victim, 10000, 'true')
                game.trait_progression(p, sim.run(), 0, True)
                self.assertEqual(p.progress['hype'], expected)
                self.assertEqual(p.consumables.get('tiny_duplicator', 0), int(expected == 15))

    def test_true_damage_inactive_win_breaks_consecutive_losses(self):
        game, p = self.field('Kennen', 'Qiyana', 'Senna')
        p.progress['true_damage_side'] = 'B'
        replay = {'events': [], 'snapshots': [{'units': []}]}
        game.trait_progression(p, replay, 0, False)
        self.assertEqual(p.progress['bling'], 26)
        game.move_piece(p, 0, 28)
        game.trait_progression(p, replay, 0, True)
        game.move_piece(p, 28, 0)
        game.trait_progression(p, replay, 0, False)
        self.assertEqual(p.progress['bling'], 52)
        self.assertEqual(p.progress['record_rounds'], 2)
