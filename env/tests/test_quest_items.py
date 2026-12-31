"""Prismatic quest progress belongs to the match and uses eligible board members."""
import unittest

from env.combat.engine import Combat
from env.game.engine import Match
from env.game.state import CHAMPIONS, Piece
from training.matchups import board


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

    def fight(self, index, count):
        """Play an eligible or short-handed board against three different teams."""
        p = self.player
        p.level = max(count, p.level)
        members = p.slots[:count]
        p.slots[:28] = [None] * 28
        front, back = iter((3, 1, 5, 2, 4, 0)), iter((21, 27, 23, 25))
        for unit in members:
            role = CHAMPIONS[unit.champion]['role_source']
            slots = front if 'Tank' in role or 'Fighter' in role else back
            p.slots[9 if 'Assassin' in role else next(slots)] = unit
        if 'fansign_hex' in self.state:
            slot = self.state['fansign_hex']
            old = p.slots.index(members[0])
            p.slots[slot], p.slots[old] = members[0], p.slots[slot]
        # The marker can change wearers. Quest progress belongs to the player.
        marker = self.trait + '_PrismaticQuestItem'
        members[index].items.append(marker)
        side = index % 2
        boards = [board(('Jazz', 'Beach Pop', 'Slayer')[index], size=5 + index)]
        boards.insert(side, self.match.combat_board(p))
        picks = [[]]
        picks.insert(side, self.match.combat_augments(p, side))
        result = Combat(boards, augments=picks, seed=index, stage=index + 2).run()
        self.assertFalse(result['truncated'])
        wearers = [u for u in result['snapshots'][0]['units'] if marker in u['items']]
        self.assertEqual([u['champion'] for u in wearers], [members[index].champion])
        self.match.consume_combat(p, result, side)
        won = result['winner'] == side
        self.match.special_after_fight(p, won, True, None)
        return won

    def check_completion(self, expected):
        self.assertEqual(self.state.get('complete', False), expected)
        self.assertEqual(self.player.progress.get('prismatic_completed', []),
                         [self.trait] if expected else [])
        events = [e['trait'] for e in self.match.events if e['kind'] == 'prismatic_quest_complete']
        self.assertEqual(events, [self.trait] if expected else [])

    def test_kda_star_threshold_and_single_reward(self):
        for i, stars in enumerate((20, 21, 22)):
            with self.subTest(stars=stars):
                p = self.select('KDA')
                for unit in p.slots[:4 + i]:
                    unit.star = 3
                self.fight(i, 8)
                self.assertEqual(self.match.active_traits(p)[self.trait], stars)
                self.check_completion(stars >= 21)
                self.match.special_after_fight(p, False, True, None)
                self.check_completion(stars >= 21)

    def test_ionic_spark_collecting_and_fielding_are_separate(self):
        for i, count in enumerate((6, 7, 10)):
            with self.subTest(count=count):
                p = self.select('IonicSpark')
                self.state['signatures'] = [unit.champion for unit in p.slots[1:10]]
                last = p.slots[0].champion
                self.fight(i, count)
                self.assertEqual(last in self.state['signatures'], count >= 7)
                self.check_completion(count == 10)

    def test_pentakill_needs_seven_members_and_level_ten(self):
        for i, (count, level) in enumerate(((6, 10), (7, 9), (7, 10))):
            with self.subTest(count=count, level=level):
                p = self.select('Pentakill')
                p.level = level
                kayle = next(u for _, u in p.board if u.champion == 'DA_Kayle19')
                kayle.star = 3
                kayle.items = ['DA_GuinsoosRageblade', 'DA_JeweledGauntlet']
                self.state.update(lightbringer=kayle.uid, lightbringer_kills=54)
                self.fight(i, count)
                self.assertGreater(kayle.kills, 0)
                self.assertEqual(self.state['lightbringer_kills'], 54 + (kayle.kills if count == 7 else 0))
                self.check_completion(count == 7 and level == 10)

    def test_heartsteel_all_four_totals_across_fights(self):
        targets = dict(physical_damage=125000, magic_damage=75000, healed=32000, mitigated=130000)
        for i, count in enumerate((6, 7, 7)):
            with self.subTest(count=count, stage=i + 2):
                self.select('Heartsteel')
                metrics = self.state['metrics'] = {key: value - 1 for key, value in targets.items()}
                if i == 1:
                    metrics['mitigated'] = 0
                before = metrics.copy()
                self.fight(i, count)
                for key in targets:
                    self.assertEqual(metrics[key] > before[key], count == 7, key)
                self.check_completion(i == 2)

    def test_true_damage_sliding_window_recovers_after_wrong_result(self):
        for i, count in enumerate((4, 5, 6)):
            with self.subTest(count=count):
                p = self.select('TrueDamage')
                pattern = self.state['pattern']
                won = self.fight(i, count)
                self.assertEqual(self.state['record'], [won] if count >= 5 else [])
                for outcome in pattern[:-1] + [not pattern[-1]]:
                    self.match.special_after_fight(p, outcome, True, None)
                self.check_completion(False)
                for outcome in pattern:
                    self.match.special_after_fight(p, outcome, True, None)
                self.assertEqual(self.state['record'], pattern if count >= 5 else [])
                self.check_completion(count >= 5)

    def test_pentakill_four_kills_do_not_carry_into_lightbringer_selection(self):
        p = self.select('Pentakill')
        p.level = 10

        def kills(n):
            events = [{'kind': 'death', 'source': '1:2', 'target': f'0:{j}'} for j in range(n)]
            self.match.quest_combat(p, {'events': events}, 1)
            self.match.special_after_fight(p, True, True, None)

        kills(4)
        kills(1)
        self.assertNotIn('lightbringer', self.state)
        kills(5)
        self.assertEqual(self.state['lightbringer'], p.slots[2].uid)
        for _ in range(9):
            kills(6)
        self.assertEqual(self.state['lightbringer_kills'], 54)
        self.check_completion(False)
        kills(1)
        self.assertEqual(self.state['lightbringer_kills'], 55)
        self.check_completion(True)
