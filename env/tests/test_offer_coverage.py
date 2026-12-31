"""Solo non-combat offer selection, immediate choices and resource conservation."""
import unittest
from copy import deepcopy
from unittest.mock import patch

from env.combat.augments import COMBAT_IDS
from env.game.augments import MODE_EXCLUDED, RECEIVED_ONLY, SUPPORTED, UNSUPPORTED
from env.game.engine import Match
from env.game.state import AUGMENTS, CHAMPIONS, ITEMS, RULES


NO_ROUND = {'DA_ComponentBuffet', 'DA_KnowYourEnemy'}


class OfferCoverageTests(unittest.TestCase):
    def test_no_round_variants_are_never_offered(self):
        self.assertEqual({cid for cid in SUPPORTED
                          if 'Augment.RoundVariant.None' in AUGMENTS[cid].get('tags', [])}, NO_ROUND)
        game = Match(23)
        for cid in sorted(NO_ROUND):
            tier = int(AUGMENTS[cid]['tier'][-1])
            for game.stage, game.round in RULES['augment_rounds']:
                with self.subTest(augment=cid, stage=game.stage):
                    with self.assertRaisesRegex(RuntimeError, 'Supported augment pool exhausted'):
                        game.offer_augment(game.players[0], tier, SUPPORTED - {cid})

    def check_inventory(self, game, player):
        game.pool.audit(game)
        units = player.units + player.overflow_units
        self.assertEqual(len({u.uid for u in units}), len(units))
        self.assertLessEqual(len(player.items), 20)
        for unit in units:
            self.assertIn(unit.champion, CHAMPIONS)
            self.assertLessEqual(len(unit.items), 3)
        for item in player.items + player.overflow_items + [i for u in units for i in u.items]:
            self.assertIn(item, ITEMS)

    def test_noncombat_offers(self):
        """Exercise selection and settlement, without asserting each reward's value."""
        for cid in sorted(SUPPORTED - set(COMBAT_IDS) - NO_ROUND):
            for pick, setting in enumerate(('starter', 'saving', 'crowded')):
                with self.subTest(augment=cid, board=setting):
                    self.check_offer(cid, setting, pick)

    def check_offer(self, cid, setting, pick):
        game = Match((23, 41, 73)[pick])
        p = game.players[0]
        row = AUGMENTS[cid]
        tier = int(row['tier'][-1])
        rounds = [i for i, name in enumerate(('Early', 'Mid', 'Late'))
                  if 'Augment.RoundVariant.' + name in row.get('tags', [])] or [1]
        game.stage, game.round = RULES['augment_rounds'][rounds[pick % len(rounds)]]
        p.level, p.gold = game.stage * 2, 30
        if setting == 'saving':
            p.level -= 1
            p.gold = 15 if game.stage == 2 else 50
            game.move_piece(p, 3, 24)  # Varus plays behind Olaf.
            core = [('Olaf', 3), ('Camille', 5), ('Ezreal', 22),
                    ('Sett', 1), ('Swain', 2), ('Lucian', 26)]
        elif setting == 'crowded':
            p.gold = 4
            # Kayn starts in the front row. Add Heartsteel and Encore.
            core = [('Sett', 1), ('Varus', 24), ('Ezreal', 22),
                    ('Lucian', 26), ('Illaoi', 5), ('KSante', 2), ('Bard', 21)]
        trait = row.get('trait')
        if trait and not game.trait_units(p, trait):
            _, champion = min((v['cost'], k) for k, v in CHAMPIONS.items()
                              if trait in v['traits'] and k not in game.unlocks)
            member = game.acquire(p, champion, grant=True)
            role = CHAMPIONS[champion]['role_source']
            destination = 25 if 'Caster' in role or 'Marksman' in role else 0
            game.move_piece(p, p.slots.index(member), destination)

        if setting != 'starter':
            for name, slot in core:
                if len(p.board) >= p.level:
                    break
                champion = 'DA_' + name + '19'
                if not p.has(champion):
                    unit = game.acquire(p, champion)
                    game.move_piece(p, p.slots.index(unit), slot)
            owned = {u.champion for u in p.units}
            recruits = [k for k, v in CHAMPIONS.items() if v['cost'] < game.stage
                        and k not in game.unlocks and k not in owned]
            bench = 2 if setting == 'saving' else 9
            for champion in game.rng.sample(recruits, bench):
                game.acquire(p, champion)
            game.add_item(p, 'DA_WarmogsArmor' if setting == 'saving' else 'DA_InfinityEdge')
            game.equip(p, len(p.items) - 1, 3 if p.slots[3] else 0)
            self.assertEqual(len(p.board), p.level)
            self.assertEqual(sum(bool(u) for u in p.slots[28:]), bench)
        self.check_inventory(game, p)

        # Narrow the random draw without bypassing any eligibility checks.
        game.phase = 'augment'
        p.augment_offers = [game.offer_augment(p, tier, SUPPORTED - {cid})]
        for _ in range(2):
            p.augment_offers.append(game.offer_augment(p, tier, p.augment_offers))
        game.apply(0, {'type': 'choose_augment', 'index': 0})
        selected = cid
        if any(token in cid for token in ('BlindBox', 'Destiny', 'PandorasBox')):
            selected, = [e['new'] for e in game.events if e['kind'] == 'augment_replacement'
                         and e['player'] == p.index and e['old'] == cid]
            self.assertIn(selected, SUPPORTED)
            self.assertNotEqual(selected, cid)
            expected = row['tier'] if 'Destiny' in cid else (
                'tier3' if 'BoxII' in cid else 'tier2')
            self.assertEqual(AUGMENTS[selected]['tier'], expected)
            self.assertNotIn(cid, p.augment_state)
        self.assertEqual(p.augments, [selected])
        self.assertIn(selected, p.augment_state)
        self.assertFalse(p.augment_offers)
        self.check_inventory(game, p)
        for _ in range(20):
            if not p.choices:
                break
            choice = p.choices[0]
            index = pick % len(choice['options'])
            if choice['kind'] == 'shop' and (setting == 'starter' or p.gold < choice['cost'] or all(p.slots[28:])):
                index = 5
            game.apply(0, {'type': 'choose_item', 'index': index})
            self.check_inventory(game, p)
        self.assertFalse(p.choices)

    def test_excluded_noncombat_ids_are_not_solo_offers(self):
        """Exclusion checks only. No partner or disabled effect is exercised."""
        partners = {'DA_Diversification', 'DA_ExperiencedShopper', 'DA_FastCannon_I', 'DA_FastCannon_II'}
        self.assertEqual(MODE_EXCLUDED - set(COMBAT_IDS), partners)
        self.assertEqual(UNSUPPORTED, {'DA_FamilyHeirlooms'})
        copies = {f'DA_19_PyramidScheme_Level{i}' for i in range(2, 9)}
        self.assertEqual(RECEIVED_ONLY, copies)
        excluded = partners | copies | {'DA_FamilyHeirlooms', 'DA_KDA19_StarPower'}
        self.assertEqual(set(AUGMENTS) - SUPPORTED - set(COMBAT_IDS), excluded)
        game = Match(23)
        p = game.players[0]
        p.level = 4
        lillia = game.acquire(p, 'DA_Lillia19', grant=True)
        game.move_piece(p, p.slots.index(lillia), 0)
        self.assertTrue(game.trait_units(p, 'DA_KDA19'))
        for cid in sorted(excluded):
            with self.subTest(augment=cid):
                for game.stage, game.round in RULES['augment_rounds']:
                    with self.assertRaisesRegex(RuntimeError, 'Supported augment pool exhausted'):
                        game.offer_augment(p, int(AUGMENTS[cid]['tier'][-1]), SUPPORTED - {cid})

    def test_pyramid_spreads_across_eight_players(self):
        """Only the original owner waits until the fight ends to transfer gold."""
        game = Match(23)
        game.stage, game.round = RULES['augment_rounds'][-1]
        owner = game.players[0]
        game.phase = 'augment'
        owner.augment_offers = [game.offer_augment(owner, 3, SUPPORTED - {'DA_19_PyramidScheme'})]
        game.apply(0, {'type': 'choose_augment', 'index': 0})
        self.assertEqual(owner.progress['pyramid_level'], 1)
        for p in game.players:
            p.gold = 10

        def settle(a, b, transfer):
            before = {p.index: p.hp for p in game.players}
            balances = [a.gold, b.gold]
            early = 0 if a is owner else transfer
            combat_board = game.combat_board

            def snapshot(player):
                self.assertEqual((a.gold, b.gold), (balances[0] + early, balances[1] - early))
                if transfer:
                    expected = a.progress['pyramid_level'] + 1 if early else 0
                    self.assertEqual(b.progress.get('pyramid_level', 0), expected)
                return combat_board(player)

            with patch.object(game, 'combat_board', side_effect=snapshot) as capture:
                replay = game.fight(a, b)
                self.assertEqual(capture.call_count, 2)
            for side, (player, opponent) in enumerate(((a, b), (b, a))):
                game.apply_outcome(player, replay, side, before, opponent)
                balances[side] += int(replay['team_outcomes'][side] == 'win')
            self.assertEqual((a.gold, b.gold), (balances[0] + transfer, balances[1] - transfer))

        for level, (source, target) in enumerate(zip(game.players, game.players[1:]), 2):
            with self.subTest(received_level=level):
                settle(source, target, 1)
                self.assertEqual(target.progress['pyramid_level'], level)
                self.assertFalse(target.augments)
                gold = owner.gold
                game.round_augments(owner)
                self.assertEqual(owner.gold - gold, 10 if level == 8 else level)
                gold = target.gold
                game.round_augments(target)
                self.assertEqual(target.gold, gold)
        settle(game.players[-1], owner, 0)
        self.assertEqual([p.progress['pyramid_level'] for p in game.players], list(range(1, 9)))
        game.pool.audit(game)

    def test_pyramid_second_side_and_empty_wallet(self):
        for gold in (0, 3):
            with self.subTest(gold=gold):
                game = Match(23)
                target, source = game.players[:2]
                target.gold, source.gold = gold, 5
                source.progress['pyramid_level'] = 8
                game.fight(target, source)
                self.assertEqual(target.progress['pyramid_level'], 8)
                self.assertEqual((target.gold, source.gold), (max(0, gold - 1), 5 + min(1, gold)))

    def test_pyramid_ignores_ghosts_and_pve(self):
        for live_level, ghost_level in ((1, 0), (2, 0), (0, 2)):
            with self.subTest(live=live_level, ghost=ghost_level):
                game = Match(23)
                live, opponent = game.players[:2]
                live.gold = opponent.gold = 10
                live.progress['pyramid_level'] = live_level
                opponent.progress['pyramid_level'] = ghost_level
                ghost = deepcopy(opponent)
                replay = game.fight(live, ghost, ghost=True)
                game.after_fight_augments(live, replay['winner'] == 0, True, ghost)
                replay = game.pve_fight(live)
                game.after_fight_augments(live, replay['winner'] == 0, False)
                self.assertEqual([(p.gold, p.progress['pyramid_level']) for p in (live, opponent, ghost)],
                                 [(10, live_level), (10, ghost_level), (10, ghost_level)])


class ExperienceGrantTests(unittest.TestCase):
    def offer(self, cid, stage):
        game = Match(23)
        p = game.players[0]
        game.stage, game.round = RULES['augment_rounds'][stage - 2]
        p.level, p.gold = 8, 10  # Keep XP below the level-up threshold.
        game.phase = 'augment'
        tier = int(AUGMENTS[cid]['tier'][-1])
        p.augment_offers = [game.offer_augment(p, tier, SUPPORTED - {cid})]
        return game, p

    def test_going_long_xp_only_after_player_combat(self):
        game, p = self.offer('DA_GoingLong', 2)
        game.apply(0, {'type': 'choose_augment', 'index': 0})
        self.assertEqual((p.gold, p.xp), (20, 0))
        game.after_fight_augments(p, True, False)
        self.assertEqual(p.xp, 0)
        for won, xp in ((True, 4), (False, 8)):
            game.after_fight_augments(p, won, True, game.players[1])
            self.assertEqual(p.xp, xp)

    def test_explosive_growth_grants_once_now_and_three_more_times(self):
        for cid, stage, amount in [('DA_ExplosiveGrowth', 3, 7), ('DA_ExplosiveGrowthPlus', 4, 9)]:
            with self.subTest(augment=cid):
                game, p = self.offer(cid, stage)
                game.apply(0, {'type': 'choose_augment', 'index': 0})
                self.assertEqual(p.xp, amount)
                for n in (2, 3, 4, 4):
                    game.combat_index += 1
                    game.round_augments(p)
                    self.assertEqual(p.xp, n * amount)

    def test_mushroom_bundles_only_grant_rolled_rewards(self):
        for cid, count in [('DA_BundleOShroomsSilver', 6), ('DA_BundleOShroomsGold', 11)]:
            with self.subTest(augment=cid):
                game, p = self.offer(cid, 2)
                # Force ordinary reroll mushrooms to isolate any guaranteed XP.
                with patch.object(game.rng, 'random', return_value=0.5), patch.object(game.rng, 'randrange', return_value=0):
                    game.apply(0, {'type': 'choose_augment', 'index': 0})
                self.assertEqual((p.xp, p.free_rerolls, p.hp), (0, count, 100))
