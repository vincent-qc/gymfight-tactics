"""Seraphine form selection, note budgets, and persistent reward boundaries."""
import heapq
import unittest
from collections import Counter

from env.combat.engine import CHAMPIONS, Combat
from env.combat.traits import INDIE, RISING_STAR, SERAPHINE, SUPERSTAR
from env.game.engine import Match
from env.tests.test_combat import spec


def singer(count, star=1):
    return dict(spec(SERAPHINE, star, pos=[3, 3]), state={'three_star_count': count})


class SeraphineTests(unittest.TestCase):
    def test_each_upgrade_is_local_and_replaces_previous_trait(self):
        for count, form in [(0, INDIE), (1, RISING_STAR), (3, RISING_STAR), (4, SUPERSTAR)]:
            sim = Combat([[singer(count)], [singer(0)]])
            self.assertEqual(set(sim.active_traits[0]), {form})
            self.assertEqual(set(sim.active_traits[1]), {INDIE})
            self.assertEqual(CHAMPIONS[SERAPHINE]['traits'], [INDIE])
        for invalid in (-1, True, 1.5):
            with self.assertRaisesRegex(ValueError, 'three_star_count'):
                Combat([[singer(invalid)], [spec()]])

    def test_notes_use_separate_coefficients_and_one_high_note_per_enemy(self):
        enemies = [spec(pos=[0, col]) for col in (1, 3, 5)]
        for star, base, extra, high in [(1, 520, 20, 45), (2, 780, 30, 68), (3, 1150, 45, 100)]:
            for count in (1, 4):
                with self.subTest(star=star, count=count):
                    sim = Combat([[singer(count, star)], enemies])
                    caster, *targets = sim.units
                    caster.stats.update(ap=150, crit=0)
                    for unit in targets:
                        unit.hp = unit.stats['max_hp'] = 50000
                    sim.invoke(caster, 'on_cast', targets[0])
                    while sim.queue:
                        sim.t, _, callback = heapq.heappop(sim.queue)
                        callback()
                    hits = [(e['target'], e['calculation']['raw']) for e in sim.events
                            if e['kind'] == 'damage' and e['source'] == caster.uid]
                    self.assertEqual(hits.count((targets[0].uid, base * 1.5 / 5)), 5)
                    self.assertEqual(sum(raw == extra * 1.5 for _, raw in hits), 6)
                    finale = Counter(uid for uid, raw in hits if raw == high * 1.5)
                    self.assertEqual(finale, Counter(u.uid for u in targets) if count == 4 else Counter())

    def test_sold_three_stars_count_and_rewards_do_not_repeat(self):
        game = Match(7)
        p = game.players[0]
        p.level = 5
        unit = game.acquire(p, SERAPHINE)
        game.move_piece(p, p.slots.index(unit), 24)
        for index, name in enumerate(('Kennen', 'Zoe', 'Kayn', 'Lillia')):
            before = p.gold
            for _ in range(3):
                piece = game.acquire(p, f'DA_{name}19', star=2)
            self.assertEqual(piece.star, 3)
            self.assertEqual(p.gold - before, 5 if index == 3 else 0)
            game.sell(p, p.slots.index(piece))
            self.assertEqual(p.consumables['lesser_duplicator'], 1)
            form = RISING_STAR if index < 3 else SUPERSTAR
            self.assertIn(form, game.active_traits(p))
            sim = Combat([game.combat_board(p), [spec()]])
            self.assertIn(form, sim.active_traits[0])
        self.assertEqual([c['source'] for c in p.choices], ['component'])
        self.assertTrue(game.pool.audit(game))

    def test_buy_promotion_counts_before_immediate_sale(self):
        for augment in ('DA_ForgeAFriend', 'DA_ConstructACompanion'):
            with self.subTest(augment=augment):
                game = Match(7)
                p = game.players[0]
                p.level = 5
                singer = game.acquire(p, SERAPHINE)
                game.move_piece(p, p.slots.index(singer), 24)
                p.augment_offers = [augment]
                game.select_augment(p, 0)
                game.buy(p, p.shop.index('DA_Kennen19'))
                slot = next(i for i, u in p.bench if u.champion == 'DA_Kennen19')
                self.assertEqual(p.slots[slot].star, 3)
                self.assertEqual(p.consumables.get('lesser_duplicator'), 1)
                game.sell(p, slot)
                self.assertIn(RISING_STAR, game.active_traits(p))
                self.assertEqual(p.consumables['lesser_duplicator'], 1)
                game.pool.audit(game)

    def test_one_follower_after_pvp_skips_carousel(self):
        game = Match(7)
        p = game.players[0]
        p.level = 5
        game.stage, game.round = 3, 3
        unit = game.acquire(p, SERAPHINE)
        game.move_piece(p, p.slots.index(unit), 24)
        replay = {'events': [], 'snapshots': [{'units': []}]}
        game.trait_progression(p, replay, 0, False)
        game.advance_round()
        self.assertEqual(game.phase, 'carousel')
        self.assertNotIn('seraphine_recent', p.progress)
        game.advance_round()
        self.assertEqual(len(p.progress['seraphine_recent']), 1)
        game.move_piece(p, 24, 28)
        game.trait_progression(p, replay, 0, True)
        game.advance_round()
        self.assertEqual(len(p.progress['seraphine_recent']), 1)
