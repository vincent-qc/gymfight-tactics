"""Champion-targeted armories from acquisition through inventory settlement."""
import unittest

from env.game.engine import Match
from env.game.gym import TFTEnv
from env.game.state import ARTIFACTS, COMPLETED, EMBLEMS, ITEMS, RADIANT, IllegalAction


CONSUMABLES = {
    'lucky_chest': 'DA_LuckyItemChest',
    'radiant_lucky_chest': 'DA_RadiantLuckyItemChest',
    'masterwork': 'DA_MasterworkUpgrade',
}


def use(kind, slot):
    return {'type': 'consumable', 'consumable': kind, 'slot': slot}


def pick(index):
    return {'type': 'choose_item', 'index': index}


class ItemChests(unittest.TestCase):
    def test_grants_accumulate_without_opening_armories_or_taking_inventory_space(self):
        game = Match(8)
        p = game.players[0]
        p.items = ['DA_InfinityEdge'] * 20
        for kind, item in CONSUMABLES.items():
            with self.subTest(kind=kind):
                self.assertFalse(game.can_equip(p.slots[3], item))
                game.add_item(p, item)
                game.reward_token(p, ITEMS[item]['name'])
                game.grant_reward_token(p, '2× ' + ITEMS[item]['name'])
                self.assertEqual(p.consumables[kind], 4)
                self.assertEqual(p.choices, [])
                self.assertEqual(p.overflow_items, [])
                self.assertEqual(p.items, ['DA_InfinityEdge'] * 20)

    def test_chests_offer_role_specific_choices_and_grant_only_selected_item(self):
        offers = {}
        for champion in ('DA_Zac19', 'DA_Zoe19', 'DA_Yunara19'):
            for kind, pool in (('lucky_chest', COMPLETED), ('radiant_lucky_chest', RADIANT)):
                with self.subTest(champion=champion, kind=kind):
                    game = Match(8)
                    p = game.players[0]
                    holder = game.acquire(p, champion)
                    before = p.items.copy()
                    game.reward_token(p, ITEMS[CONSUMABLES[kind]]['name'])
                    game.apply(0, use(kind, p.slots.index(holder)))
                    self.assertEqual(game.action_phase(p), 'armory')
                    self.assertEqual(p.consumables[kind], 0)
                    self.assertEqual(holder.items, [])
                    self.assertEqual(p.items, before)
                    options = p.choices[0]['options']
                    self.assertGreater(len(options), 1)
                    self.assertEqual(len(set(options)), len(options))
                    self.assertTrue(set(options) <= set(pool))
                    if kind == 'lucky_chest':
                        offers[champion] = frozenset(game.radiant(i) for i in options)
                    else:
                        self.assertEqual(set(options), offers[champion])
                    with self.assertRaises(IllegalAction):
                        game.apply(0, pick(len(options)))
                    game.apply(0, pick(1))
                    self.assertEqual(p.items, before + [options[1]])
                    self.assertEqual(holder.items, [])
                    self.assertEqual(game.action_phase(p), 'planning')
                    self.assertTrue(game.pool.audit(game))
        self.assertEqual(len(set(offers.values())), 3)

    def test_gym_chests_on_fully_equipped_board_unit_with_full_inventory(self):
        for kind in ('lucky_chest', 'radiant_lucky_chest'):
            with self.subTest(kind=kind):
                env = TFTEnv()
                env.reset(seed=8)
                game = env.game
                p = game.players[0]
                gear = ['DA_InfinityEdge', 'DA_Deathblade', 'DA_BlueBuff']
                p.slots[3].items = gear.copy()
                p.items = ['DA_WarmogsArmor'] * 20
                p.consumables[kind] = 2
                action = env.action_id(use(kind, 3))
                self.assertTrue(env.action_masks()[action])
                obs, _, _, _, info = env.step(action)
                self.assertEqual(info['phase'], 'armory')
                self.assertFalse(obs['action_mask'][action])
                self.assertEqual(p.consumables[kind], 1)
                options = p.choices[0]['options']
                self.assertEqual(obs['action_mask'].sum(), len(options))
                env.step(env.action_id(pick(0)))
                self.assertEqual(p.overflow_items, [options[0]])
                self.assertEqual(p.items, ['DA_WarmogsArmor'] * 20)
                self.assertEqual(p.slots[3].items, gear)

    def test_masterwork_filters_mixed_gear_and_only_removes_selected_original(self):
        game = Match(8)
        p = game.players[0]
        before = p.items.copy()
        holder = game.acquire(p, 'DA_Zoe19', items=['DA_BlueBuff', ARTIFACTS[0], 'DA_AdaptiveHelm'])
        p.consumables['masterwork'] = 1
        game.apply(0, use('masterwork', p.slots.index(holder)))
        self.assertEqual(p.choices[0]['options'], ['DA_BlueBuffRadiant', 'DA_AdaptiveHelm_Radiant'])
        with self.assertRaises(IllegalAction):
            game.apply(0, pick(2))
        self.assertEqual(holder.items, ['DA_BlueBuff', ARTIFACTS[0], 'DA_AdaptiveHelm'])
        game.apply(0, pick(1))
        self.assertEqual(holder.items, ['DA_BlueBuff', ARTIFACTS[0]])
        self.assertEqual(p.items, before + ['DA_AdaptiveHelm_Radiant'])
        self.assertEqual(p.consumables['masterwork'], 0)
        self.assertEqual(p.choices, [])

    def test_masterwork_has_a_matching_radiant_for_each_craftable_item(self):
        game = Match(8)
        p = game.players[0]
        p.items.clear()
        p.consumables['masterwork'] = len(COMPLETED)
        for original in COMPLETED:
            with self.subTest(original=original):
                p.slots[3].items = [original]
                game.apply(0, use('masterwork', 3))
                game.apply(0, pick(0))
                self.assertEqual(p.slots[3].items, [])
                upgraded = (p.items + p.overflow_items)[-1]
                self.assertEqual(upgraded.replace('_Radiant', 'Radiant'), original + 'Radiant')
        self.assertCountEqual(p.items + p.overflow_items, RADIANT)
        self.assertEqual(p.consumables['masterwork'], 0)

    def test_invalid_targets_and_missing_charges_are_masked_and_rejected(self):
        env = TFTEnv()
        env.reset(seed=8)
        game = env.game
        p = game.players[0]
        before = p.items.copy()
        for kind in CONSUMABLES:
            cases = [(0, 1, []), (3, 0, ['DA_BlueBuff'] if kind == 'masterwork' else [])]
            if kind == 'masterwork':
                cases += [(3, 1, []), (3, 1, [before[0], RADIANT[0], EMBLEMS[0]])]
            for slot, count, gear in cases:
                with self.subTest(kind=kind, slot=slot, count=count, gear=gear):
                    p.consumables[kind] = count
                    p.slots[3].items = gear.copy()
                    action = use(kind, slot)
                    self.assertFalse(env.action_masks()[env.action_id(action)])
                    with self.assertRaises(IllegalAction):
                        game.apply(0, action)
                    self.assertEqual(p.consumables[kind], count)
                    self.assertEqual(p.slots[3].items, gear)
                    self.assertEqual(p.choices, [])
                    self.assertEqual(p.items, before)
