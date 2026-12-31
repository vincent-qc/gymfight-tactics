"""Special gear across early, midgame and late fights."""
import unittest

from env.combat.augments import recommended
from env.combat.engine import Combat
from env.combat.items import BARD_HORN, GU_FENG_SCROLLS, TACTICIANS
from env.game.engine import Match
from env.game.state import CHAMPIONS, ITEMS, IllegalAction
from training.matchups import STAGES, board

QUESTS = {cid for cid, row in ITEMS.items() if 'Item.Equippable.RemovedOnBench' in row.get('tags', ())}


class SpecialGearTests(unittest.TestCase):
    def test_horn_attack_mana_and_owner_xp(self):
        for star, (size, team, enemy) in enumerate(((5, 'Jazz', 'Beach Pop'), (6, 'Jazz', 'Hyperpop'),
                                                   (8, 'Illbeats', 'Pentakill')), 1):
            with self.subTest(star=star):
                game = Match(7)
                p = game.players[0]
                game.sell(p, 3)
                p.level = size
                for unit in board(team, size=size):
                    name = unit['champion']
                    cid = name if name in CHAMPIONS else f'DA_{name}19'
                    row, col = unit['position']
                    slot = row * 7 + col
                    if name == 'Bard':
                        bard_slot = slot
                        unit.update(star=star, items=['DA_SpearOfShojin', 'DA_GuinsoosRageblade'])
                    piece = game.acquire(p, cid, unit['star'], items=unit['items'])
                    game.move_piece(p, p.slots.index(piece), slot)
                game.equip(p, p.items.index(BARD_HORN), bard_slot)
                side = size % 2
                teams = [board(enemy, size=size)]
                teams.insert(side, game.combat_board(p))
                sim = Combat(teams, seed=7, stage=STAGES[size])
                bard = next(u for u in sim.living(side) if u.cid == 'DA_Bard19')
                self.assertEqual(bard.stat('max_mana'), bard.definition['base_stats']['max_mana'] + 130)
                result = sim.run()
                self.assertFalse(result['truncated'])
                events = [e for e in result['events'] if e['source'] == bard.uid]
                self.assertEqual(next(e['amount'] for e in events if e.get('reason') == 'bard_horn'),
                                 (2, 7, 20)[star - 1])
                casts = [e for e in events if e['kind'] == 'economy_cast']
                self.assertTrue(casts)
                self.assertLessEqual(sum(e['t'] >= 30 for e in casts), 1)
                before = p.xp
                game.consume_combat(p, result, side)
                self.assertEqual(p.xp - before, len(casts))
                game.pool.audit(game)

    def test_horn_respects_bench_and_neutral_rounds(self):
        game = Match(7)
        p = game.players[0]
        p.level = 6
        bard = game.acquire(p, 'DA_Bard19')
        game.move_piece(p, p.slots.index(bard), 21)
        with self.assertRaises(IllegalAction):
            game.equip(p, p.items.index(BARD_HORN), 3)
        game.equip(p, p.items.index(BARD_HORN), 21)
        result = game.pve_fight(p)
        self.assertEqual(result['snapshots'][0]['units'][1]['stats']['max_mana'],
                         CHAMPIONS['DA_Bard19']['base_stats']['max_mana'])
        self.assertNotIn('economy_cast', {e['kind'] for e in result['events']})
        self.assertEqual(bard.items, [BARD_HORN])
        game.move_piece(p, 21, 28)
        self.assertEqual(bard.items, [])
        game.move_piece(p, 28, 21)
        self.assertEqual(p.items.count(BARD_HORN), 1)

    def test_slammin_ignores_the_horn_but_checks_normal_gear(self):
        for augment in ('DA_Slammin', 'DA_SlamminPlus'):
            game = Match(7)
            p = game.players[0]
            p.level = 8
            p.augment_offers = [augment]
            game.select_augment(p, 0)
            before = p.xp
            p.items = [BARD_HORN]
            game.after_fight_augments(p, won=False)
            self.assertEqual(p.xp, before + 2)
            game.add_item(p, 'DA_Component_BFSword')
            game.after_fight_augments(p, won=True)
            self.assertEqual(p.xp, before + 2)

    def test_forced_bench_removes_only_the_horn(self):
        game = Match(7)
        p = game.players[0]
        p.level = 2
        game.sell(p, 3)
        game.acquire(p, 'DA_Nunu19')
        game.move_piece(p, 28, 3)
        bard = game.acquire(p, 'DA_Bard19', items=['DA_BlueBuff'])
        game.move_piece(p, 28, 21)
        game.equip(p, p.items.index(BARD_HORN), 21)
        p.level = 1
        game.prepare_board(p)
        self.assertIn(bard, p.slots[28:])
        self.assertEqual(bard.items, ['DA_BlueBuff'])
        self.assertEqual(p.items.count(BARD_HORN), 1)

    def test_quest_markers_return_on_bench_swap(self):
        for item in QUESTS:
            with self.subTest(item=item):
                game = Match(7)
                p = game.players[0]
                p.slots[3].items = [item, 'DA_Deathblade']
                game.acquire(p, 'DA_Taric19')
                game.move_piece(p, 28, 3)
                self.assertEqual(p.slots[28].items, ['DA_Deathblade'])
                self.assertEqual(p.items.count(item), 1)

    def test_scrolls_and_tactician_recipes_in_team_fights(self):
        for item in sorted(set(TACTICIANS) | GU_FENG_SCROLLS):
            for size, name, enemy, champ in ((5, 'Jazz', 'Slayer', 'Janna'),
                                              (7, 'Hyperpop', 'Classical', 'Xayah'),
                                              (9, 'Gu Feng', 'True Damage', 'Wukong')):
                with self.subTest(size=size, item=item):
                    team = board(name, size=size)
                    slot = 0 if size == 9 else len(team) - 1
                    team[slot].update(champion=champ, items=[item])
                    side = int(size == 7)
                    teams = [board(enemy, flip=True, size=size)]
                    teams.insert(side, team)
                    picks = [[]]
                    picks.insert(side, ['DA_URF'])
                    sim = Combat(teams, stage=STAGES[size], seed=size, augments=picks)
                    unit = sim.living(side)[slot]
                    if item in TACTICIANS:
                        grants = [e['value'] for e in sim.events if e.get('source') == unit.uid
                                  and e.get('stat') == 'mana_regen' and e['rule_id'] == 'augments.DA_URF.start']
                        self.assertEqual(grants, [3])
                    elif item == 'DA_Heavenscale19_HeavenlyPrayer':
                        self.assertIn(unit.items[1], recommended(unit))
                    else:
                        self.assertGreaterEqual(unit.stat('mana_regen'), 3)
                    replay = sim.run()
                    self.assertFalse(replay['truncated'])
                    self.assertGreater(unit.attacks + unit.casts, 0)
