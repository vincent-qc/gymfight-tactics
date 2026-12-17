"""Kobuko enters combat with the health granted by his persistent Hype."""
import unittest

from env.combat.engine import Combat


class KobukoHypeTests(unittest.TestCase):
    def board(self, hype, **overrides):
        first = dict(champion='DA_Kobuko19', position=[0, 4], star=2,
                     state=dict(hyperpop_hype=hype, hype_level=1, **overrides))
        second = dict(champion='DA_Kobuko19', position=[1, 4], state={'hyperpop_hype': hype})
        ziggs = dict(champion='DA_Ziggs19', position=[3, 6])
        sett = dict(champion='DA_Sett19', position=[0, 3])
        return Combat([[first, second, ziggs, sett], [sett.copy()]]).snapshots[0]['units'][:2]

    def test_passive_fills_only_strongest_including_frontman_multiplier(self):
        base, other = self.board(0)
        self.assertEqual(base['hp'], base['max_hp'])
        for hype in (12, 23):
            strongest, weaker = self.board(hype)
            self.assertAlmostEqual(strongest['max_hp'] - base['max_hp'], hype * .75 * 1.15, places=2)
            self.assertEqual(strongest['hp'], strongest['max_hp'])
            self.assertEqual(weaker['hp'], other['hp'])
            self.assertEqual(weaker['max_hp'], other['max_hp'])

    def test_explicit_starting_health_still_wins(self):
        for health in (0, 325):
            strongest, _ = self.board(12, hp=health)
            self.assertEqual(strongest['hp'], health)
            self.assertEqual(strongest['alive'], health > 0)
