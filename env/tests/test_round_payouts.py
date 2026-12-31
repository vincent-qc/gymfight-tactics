"""Round and stage rewards, including transitions after neutral fights."""
import unittest
from collections import Counter

from env.game.augments import SUPPORTED
from env.game.engine import Match
from env.game.state import AUGMENTS, CHAMPIONS, RULES


def inventory(p):
    counts = Counter()
    for unit in p.units + p.overflow_units:
        counts[unit.cost] += unit.copies
    return counts


class RoundPayoutTests(unittest.TestCase):
    def select(self, name, stage):
        self.game = game = Match(23)
        self.cid = cid = 'DA_' + name
        p = game.players[0]
        game.stage, game.round = RULES['augment_rounds'][stage - 2]
        game.phase = 'augment'
        self.initial, self.gold = inventory(p), p.gold
        p.augment_offers = [game.offer_augment(p, int(AUGMENTS[cid]['tier'][-1]), SUPPORTED - {cid})]
        game.apply(0, {'type': 'choose_augment', 'index': 0})
        return p

    def advance(self, p, stage, round_number):
        self.game.stage, self.game.round = stage, round_number
        self.game.combat_index += 1
        self.game.round_augments(p, new_stage=round_number == 1)
        self.game.pool.audit(self.game)

    def test_slice_of_life_stage_cost_and_single_five_cost(self):
        p = self.select('SliceOfLife', 2)
        expected = self.initial + Counter({2: 1})
        self.assertEqual(inventory(p), expected)
        for stage in range(2, 7):
            for rd in (1, 2, 3, 5, 6, 7):
                if (stage, rd) == (2, 1):
                    continue
                self.advance(p, stage, rd)
                if stage < 5 and rd in (1, 5) or (stage, rd) == (5, 1):
                    expected[stage] += 1
                self.assertEqual(inventory(p), expected, (stage, rd))

    def test_luxury_subscription_only_next_two_stages(self):
        p = self.select('LuxurySubscription', 3)
        for stage, rd in ((3, 3), (3, 7), (4, 1), (4, 2), (5, 1), (6, 1)):
            self.advance(p, stage, rd)
            count = min(stage - 2, 3)
            self.assertEqual(inventory(p), self.initial + Counter({1: 3 * count, 5: count}))
            self.assertEqual(p.gold - self.gold, 5 * count)

    def test_expedition_refills_bench_before_next_round(self):
        p = self.select('Expedition', 2)
        self.assertEqual(inventory(p), self.initial + Counter({3: 1}))
        for cid in sorted(CHAMPIONS):
            if cid not in self.game.unlocks and not p.has(cid):
                self.game.acquire(p, cid, grant=True)
            if p.overflow_units:
                break
        last, waiting = p.slots[36], p.overflow_units[0]
        self.advance(p, 2, 2)
        self.assertIs(p.slots[36], waiting)
        self.assertFalse(p.overflow_units)
        self.assertEqual(p.augment_state[self.cid]['consumed'], last.cost)

    def test_pilfer_first_kill_and_one_time_threshold(self):
        p = self.select('Pilfer', 3)
        five = next(cid for cid, row in CHAMPIONS.items() if row['cost'] == 5 and cid not in self.game.unlocks)
        for n, first in enumerate([five] * 4 + ['DA_Olaf19', five], 1):
            replay = {'snapshots': [{'units': [{'id': '1:0', 'team': 1, 'champion': first},
                                             {'id': '1:1', 'team': 1, 'champion': 'DA_Ziggs19'}]}],
                      'events': [{'kind': 'death', 'source': '0:0', 'target': target}
                                 for target in ('1:0', '1:1')]}
            self.game.consume_combat(p, replay, 0)
            before = p.count(first)
            self.advance(p, 3, 3)
            self.assertEqual(p.count(first), before + 1)
            self.assertEqual(p.items.count('DA_ThiefsGloves'), int(n >= 5))
        before = inventory(p)
        self.game.pve_fight(p)
        self.advance(p, 4, 1)
        self.assertEqual(inventory(p), before)
