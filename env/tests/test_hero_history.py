"""Game history must follow the copy that receives the hero transformation."""
import unittest

from env.combat.engine import Combat
from env.game.engine import Match
from env.game.state import Piece, Player
from training.loadouts import HEROES
from training.matchups import board


class HeroHistoryTests(unittest.TestCase):
    def test_kennen_burn_kill_counts_once_even_after_death(self):
        for posthumous in (False, True):
            with self.subTest(posthumous=posthumous):
                game = Match(7)
                augment = 'DA_Kennen19_HeroAugment'
                player = Player(0, augments=[augment], augment_state={augment: {}})
                player.slots[2] = Piece('j', 'DA_Jax19')
                player.slots[3] = Piece('k', 'DA_Kennen19', items=['DA_RedBuff'], kills=2)

                def combat():
                    enemy = {'champion': 'DA_Taric19', 'position': [0, 3]}
                    return Combat([game.combat_board(player), [enemy]], traits=False,
                                  augments=[game.combat_augments(player, 0), []])

                sim = combat()
                _, kennen, victim = sim.units
                for unit in sim.units:
                    unit.next_action = 10
                victim.hp = 5
                sim.damage(kennen, victim, 1, 'true')
                if posthumous:
                    sim.damage(victim, kennen, 5000, 'true')
                replay = sim.run()
                game.consume_combat(player, replay, 0)
                self.assertEqual(player.slots[3].kills, 3)
                end = replay['snapshots'][-1]['units'][1]['counters']['augment_hero']
                self.assertEqual(end['kills'], 1)
                self.assertEqual(end['permanent_true_damage'], 6)
                self.assertEqual(combat().units[1].kernel_state['augment_hero']['permanent_true_damage'], 6)

    def test_transformation_and_cybernetics_follow_an_artifact_between_rounds(self):
        artifacts = {'Annie': 'Dawncore', 'Elise': 'LichBane', 'Kennen': 'Manazane',
                     'Lillia': 'BlightingJewel', 'Olaf': 'NavoriFlickerblade',
                     'Renekton': 'TitanicHydra', 'Sett': 'InfinityForce'}
        self.assertEqual(set(HEROES), {f'DA_{name}19' for name in artifacts})
        for name, item in artifacts.items():
            with self.subTest(champion=name, artifact=item):
                self.transfer(name, 'DA_Artifact_' + item)

    def transfer(self, name, artifact):
        game = Match(19)
        game.stage = 3
        p = game.players[0]
        game.sell(p, 3)
        p.level = 6
        cid = f'DA_{name}19'
        cyber = 'DA_CyberneticImplants_Gold'
        p.augments = [HEROES[cid], cyber]
        p.augment_state = {key: {} for key in p.augments}
        main = 24 if name in ('Annie', 'Olaf') else 1
        tank = 'Tibbers' if name == 'Annie' else 'Ekko'
        for slot, champion in ((main, name), (5, name), (3, tank),
                               (2, 'Gragas'), (21, 'Lux'), (26, 'Neeko')):
            unit = game.acquire(p, f'DA_{champion}19', star=2)
            game.move_piece(p, p.slots.index(unit), slot)
        game.add_item(p, artifact)
        game.reward_token(p, 'Item Remover')
        for side, opponent in enumerate(('Slayer', 'Beach Pop')):
            if side:
                game.apply(0, dict(type='consumable', consumable='remover', slot=main))
                if main == 24:
                    game.move_piece(p, 5, 22)
                    game.move_piece(p, 24, 5)
                    main = 22
                else:
                    main = 5
            game.apply(0, dict(type='equip', item=p.items.index(artifact), slot=main))
            boards = [board(opponent, size=6)]
            boards.insert(side, game.combat_board(p))
            choices = [['Healing Orbs']]
            choices.insert(side, game.combat_augments(p, side))
            sim = Combat(boards, stage=3, seed=373 + side, augments=choices)
            target = f'{side}:{[slot for slot, _ in p.board].index(main)}'
            marked = [u for u in sim.units if 'augment_hero' in u.kernel_state]
            self.assertEqual([u.uid for u in marked], [target])
            self.assertEqual(marked[0].items, [artifact])
            self.assertEqual([(e['source'], e['value']) for e in sim.events
                              if e['rule_id'] == f'augments.{cyber}.start'
                              and e.get('stat') == 'max_hp'], [(target, 100)])
            if name == 'Kennen':
                self.assertEqual(marked[0].kernel_state['augment_hero']['permanent_true_damage'],
                                 2 * p.slots[main].kills)
            replay = sim.run()
            self.assertFalse(replay['truncated'])
            self.assertGreater(marked[0].attacks + marked[0].casts, 0)
            game.consume_combat(p, replay, side)
            self.assertTrue(game.pool.audit(game))

    def test_duplicate_kennen_history_follows_transformed_actor(self):
        game = Match(7)
        augment = 'DA_Kennen19_HeroAugment'
        for side in (0, 1):
            for star, items in [(2, []), (1, ['DA_Component_GiantsBelt']), (1, [])]:
                with self.subTest(side=side, star=star, items=items):
                    p = Player(side, augments=[augment], augment_state={augment: {}})
                    p.slots[0] = Piece('z', 'DA_Kennen19', kills=2)
                    p.slots[9] = Piece('a', 'DA_Kennen19', star=star, items=items, kills=7)
                    p.slots[28] = Piece('bench', 'DA_Kennen19', star=3, kills=40)
                    boards = [[], []]
                    boards[side] = game.combat_board(p)
                    boards[1-side] = [{'champion': 'DA_Taric19', 'position': [0, 0]}]
                    augments = [[], []]
                    augments[side] = game.combat_augments(p, side)
                    sim = Combat(boards, augments=augments, traits=False)
                    first, second = sim.living(side)
                    self.assertNotIn('augment_hero', first.kernel_state)
                    self.assertEqual(second.kernel_state['augment_hero']['permanent_true_damage'], 14)

    def test_benched_kennen_supplies_no_history(self):
        augment = 'DA_Kennen19_HeroAugment'
        p = Player(0, augments=[augment], augment_state={augment: {}})
        p.slots[28] = Piece('bench', 'DA_Kennen19', kills=40)
        self.assertNotIn('kills_before', Match(7).combat_augments(p, 0)[0]['state'])
