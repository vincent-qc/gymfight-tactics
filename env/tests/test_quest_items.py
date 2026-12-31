"""Prismatic quest progress belongs to the match and uses eligible board members."""
import unittest

from env.game.engine import Match
from env.game.state import CHAMPIONS, Piece


class QuestItemTests(unittest.TestCase):
    def select(self, name, stars=2):
        self.match = Match(23)
        self.player = p = self.match.players[0]
        self.cid = f'DA_19_{name}PrismaticTour'
        p.augment_offers = [self.cid]
        self.match.phase = 'augment'
        self.match.apply(0, {'type': 'choose_augment', 'index': 0})
        self.state = p.augment_state[self.cid]
        self.trait = self.state['trait']
        members = [cid for cid, row in CHAMPIONS.items() if self.trait in row['traits']]
        p.slots[:] = [None] * len(p.slots)
        for i, cid in enumerate(members):
            p.slots[i] = Piece(str(i), cid, stars)
        return p

    def test_kda_counts_only_the_copy_wearing_the_emblem(self):
        p = self.select('KDA', 3)
        p.slots[6:8] = [Piece('holder', 'DA_Annie19', 1, ['DA_KDA19_Emblem']),
                        Piece('other', 'DA_Annie19', 3)]
        self.assertEqual(self.match.active_traits(p)[self.trait], 19)
        self.assertFalse(self.match.quest_complete(p, self.cid, True))
        p.slots[6].items, p.slots[7].items = [], p.slots[6].items
        self.assertEqual(self.match.active_traits(p)[self.trait], 21)
        self.assertTrue(self.match.quest_complete(p, self.cid, True))

    def test_heartsteel_counts_only_friendly_damage_on_side_one(self):
        p = self.select('Heartsteel')
        events = [{'kind': 'damage', 'source': source, 'target': target,
                   'damage_type': 'magic', 'amount': 100, 'shield_damage': 25}
                  for source, target in [('1:0', '0:0'), ('0:0', '1:0')]]
        self.match.quest_combat(p, {'events': events}, 1)
        self.assertEqual(self.state['metrics']['magic_damage'], 125)

    def test_pentakill_counts_only_subsequent_lightbringer_kills(self):
        p = self.select('Pentakill')
        events = [{'kind': 'death', 'source': '0:0', 'target': f'1:{i}'} for i in range(5)]
        self.match.quest_combat(p, {'events': events}, 0)
        self.assertEqual(self.state['lightbringer_kills'], 0)
        p.slots[0], p.slots[1] = p.slots[1], p.slots[0]
        events[0]['source'] = '0:1'
        self.match.quest_combat(p, {'events': events}, 0)
        self.assertEqual(self.state['lightbringer_kills'], 1)

    def test_ionic_spark_requires_distinct_two_star_signatures(self):
        p = self.select('IonicSpark')
        slot = self.state['fansign_hex']
        members = [unit for _, unit in p.board]
        for unit in members:
            old = p.slots.index(unit)
            p.slots[old], p.slots[slot] = p.slots[slot], unit
            unit.star = 1
            self.match.quest_combat(p, {}, 0)
            self.assertNotIn(unit.champion, self.state["signatures"])
            unit.star = 2
            for _ in range(2):
                self.match.quest_combat(p, {}, 0)
        self.assertEqual(len(self.state['signatures']), 10)
        self.assertTrue(self.match.quest_complete(p, self.cid, True))

    def test_true_damage_records_only_eligible_fights(self):
        p = self.select('TrueDamage')
        saved = p.slots[4:6]
        p.slots[4:6] = [None, None]
        self.assertFalse(self.match.quest_complete(p, self.cid, True))
        self.assertEqual(self.state['record'], [])
        p.slots[4:6] = saved
        for won in self.state['pattern'][:-1]:
            self.assertFalse(self.match.quest_complete(p, self.cid, won))
        self.assertTrue(self.match.quest_complete(p, self.cid, self.state['pattern'][-1]))
