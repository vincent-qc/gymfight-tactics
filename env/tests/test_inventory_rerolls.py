"""Follow each item through the Gym action mask, Pandora, bench and Reforger."""
import unittest
from unittest.mock import patch

from env.combat.items import BARD_HORN, GU_FENG_SCROLLS, is_consumable
from env.game.gym import ITEM_INDEX, TFTEnv
from env.game.state import ITEMS, IllegalAction


GEAR = {cid: row for cid, row in ITEMS.items() if not is_consumable(cid)}


def alternatives(cid):
    # Derive the draw pool from item classifications independently of the
    # inventory's ID-to-pool mapping. Prodigy's recipe alias isn't a second draw.
    category = GEAR[cid]['category_source']
    if category in ('misc', 'support'):
        return []
    return [key for key, row in GEAR.items() if row['category_source'] == category
            and key != 'TFT_Emblem_CHANGEME']


class InventoryRerolls(unittest.TestCase):
    def act(self, expected=True, **action):
        allowed = self.env.action_masks()[self.env.action_id(action)]
        self.assertEqual(bool(allowed), expected, action)
        if expected:
            self.game.apply(0, action)
        else:
            before = self.player.snapshot(True)
            with self.assertRaises(IllegalAction):
                self.game.apply(0, action)
            self.assertEqual(self.player.snapshot(True), before)

    def check_item(self, cid):
        self.env = TFTEnv(domain_randomization=False)
        self.env.reset(seed=7)
        self.game = game = self.env.game
        self.player = p = game.players[0]
        p.level = 6
        p.augment_offers = ['DA_PandorasItemsI']
        game.select_augment(p, 0)
        name = 'Bard' if cid == BARD_HORN else 'Xayah' if cid in GU_FENG_SCROLLS else 'Ashe'
        unit = game.acquire(p, f'DA_{name}19')
        self.act(type='move', source=p.slots.index(unit), target=22)
        # Two protected neighbors expose accidental rerolls of the whole bench.
        protected = ['DA_ChaliceOfPower', 'DA_ZekesHerald']
        p.items = [protected[0], cid, protected[1]]
        if cid == BARD_HORN or cid in GU_FENG_SCROLLS:
            self.act(False, type='equip', item=1, slot=3)
        self.act(type='equip', item=1, slot=22)
        self.assertEqual(unit.items, [cid])
        self.assertEqual(self.env.observe()['units'][0, 22, 2], ITEM_INDEX[cid])

        # A loose copy can change at round start. The equipped original stays
        # in place, even if both items grant additional team capacity.
        family = alternatives(cid)
        game.add_item(p, cid)
        capacity = p.level + 2 * (GEAR[cid]['category_source'] == 'spatula')
        self.assertEqual(game.team_cap(p), capacity)
        with patch.object(game.rng, 'choice', wraps=game.rng.choice) as draw:
            game.round_augments(p)
        if family:
            self.assertEqual(draw.call_count, 1)
            self.assertCountEqual(draw.call_args.args[0], family)
            self.assertIn(p.items[-1], family)
        else:
            draw.assert_not_called()
            self.assertEqual(p.items[-1], cid)
        self.assertEqual(unit.items, [cid])
        self.assertEqual(p.items[:2], protected)
        loose = list(p.items)

        game.grant_consumable(p, 'remover')
        self.act(type='move', source=22, target=28)
        auto = cid == BARD_HORN or cid.endswith('_PrismaticQuestItem')
        self.assertEqual(unit.items, [] if auto else [cid])
        self.act(not auto, type='consumable', consumable='remover', slot=28)
        self.assertEqual((p.items, unit.items, p.consumables['remover']), (loose + [cid], [], int(auto)))
        self.act(type='move', source=28, target=22)

        game.grant_consumable(p, 'reforger')
        with patch.object(game.rng, 'choice', wraps=game.rng.choice) as draw:
            self.act(bool(family), type='consumable', consumable='reforger', slot=3)
        result = p.items[3]
        if family:
            # Reforger, unlike Pandora, must not return the original item.
            pool = [k for k in family if GEAR[k]['name'] != GEAR[cid]['name']]
            self.assertEqual(draw.call_count, 1)
            self.assertCountEqual(draw.call_args.args[0], pool)
            self.assertIn(result, pool)
        else:
            draw.assert_not_called()
            self.assertEqual(result, cid)
        self.assertEqual(p.consumables['reforger'], int(not family))
        self.assertEqual(list(self.env.observe()['items'][:4]), [ITEM_INDEX[k] for k in loose + [result]])
        self.act(type='equip', item=3, slot=22)
        self.assertEqual(p.items, loose)
        self.assertEqual(game.combat_board(p)[1]['items'], [result])
        self.assertEqual(game.team_cap(p), capacity)
        self.assertTrue(game.pool.audit(game))


for item in GEAR:
    setattr(InventoryRerolls, 'test_' + item, lambda self, cid=item: self.check_item(cid))
