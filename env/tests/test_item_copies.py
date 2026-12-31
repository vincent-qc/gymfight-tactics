"""Independent equipment instances and inventory boundaries."""
import unittest

from env.combat import items
from env.combat.engine import Combat
from env.game.engine import Match
from env.game.inventory import Inventory
from env.game.state import Piece
from env.tests.test_combat import spec
from env.tests.test_mechanics import damage


def duel(cid):
    sim = Combat([[spec('DA_Taric19', items=[cid, cid])], [spec()]], traits=False)
    return sim, *sim.units


class ItemCopiesTests(unittest.TestCase):
    def test_cappa_keeps_earned_hats_per_equipped_copy(self):
        game = Match(7)
        p = game.players[0]
        item = 'DA_Artifact_CappaJuice'

        def equip():
            game.add_item(p, item)
            game.equip(p, p.items.index(item), 3)

        def start():
            return Combat([game.combat_board(p), [spec()]], traits=False)

        def finish(win):
            sim = start()
            source, target = sim.units if win else sim.units[::-1]
            sim.later(sim.dt, lambda: sim.damage(source, target, 5000, 'true'))
            game.consume_combat(p, sim.run(), 0)

        equip()
        for _ in range(4):
            finish(True)
        equip()
        self.assertEqual(start().units[0].stat('ap'), 154)
        finish(True)
        self.assertEqual(start().units[0].stat('ap'), 156)
        finish(False)
        holder = start().units[0]
        rules = holder.items_state['rules']
        self.assertEqual([rules[key]['hats'] for key in (item, item+'#2')], [4, 0])
        self.assertEqual(holder.stat('ap'), 154)
        p.consumables['remover'] = 1
        game.use_consumable(p, 'remover', 3)
        game.equip(p, p.items.index(item), 3)
        self.assertEqual(start().units[0].stat('ap'), 125)

    def test_all_unique_artifacts_rejected_in_both_paths(self):
        unique = [cid for cid, row in items.CATALOG.items()
                  if 'Unique - only 1 per champion' in row.get('description', '')]
        self.assertEqual(len(unique), 7)
        for cid in unique:
            with self.subTest(cid=cid):
                with self.assertRaises(ValueError):
                    items.resolve([cid, items.CATALOG[cid]['name']])
                holder = Piece('tank', 'DA_Taric19', items=[cid])
                self.assertFalse(Inventory().can_equip(holder, cid))

    def test_bloodthirster_threshold_triggers_once_per_copy(self):
        sim, u, enemy = duel('DA_Bloodthirster')
        u.hp = u.stat('max_hp') / 2
        before = u.stat('vamp')
        for _ in range(3):
            items.on_damaged(sim, u, enemy, 1)
        self.assertEqual(len(u.shields), 2)
        self.assertAlmostEqual(u.stat('vamp') - before, .30)

    def test_titans_resolve_stacks_and_caps_per_copy(self):
        sim, u, enemy = duel('DA_TitansResolve')
        before = u.stat('ap')
        for _ in range(13):
            items.on_attack(sim, u, enemy)
        self.assertAlmostEqual(u.stat('ap') - before, 52)
        self.assertNotIn('immune', u.status)
        for _ in range(13):
            items.on_damaged(sim, u, enemy, 1)
        self.assertAlmostEqual(u.stat('ap') - before, 100)
        self.assertGreater(u.status['immune'], 0)

    def test_gargoyles_update_independently_and_revert(self):
        sim, u, enemy = duel('DA_GargoyleStoneplate')
        enemy.target = None
        before = u.stat('armor')
        enemy.target = u.uid
        self.assertEqual(u.stat('armor'), before + 20)
        enemy.target = None
        self.assertEqual(u.stat('armor'), before)

    def test_gargoyle_mitigation_tracks_targets_between_ticks(self):
        normal = 'DA_GargoyleStoneplate'
        radiant = normal + '_Radiant'
        for gear, gain in (([normal], 10), ([radiant], 20), ([normal, normal], 20), ([normal, radiant], 30)):
            for kind, stat in (('physical', 'armor'), ('magic', 'mr')):
                with self.subTest(gear=gear, kind=kind):
                    sim = Combat([[spec('DA_Taric19', items=gear)],
                                  [spec('DA_Ashe19'), spec('DA_Ashe19', pos=[0, 1])]], traits=False)
                    holder, first, second = sim.units
                    base = holder.stats[stat]
                    self.assertEqual(holder.stat(stat), base + 2 * gain)

                    def check(count):
                        lost = sim.damage(first, holder, 100, kind, can_crit=False)
                        self.assertAlmostEqual(lost, 10000 / (100 + base + count * gain))

                    check(2)
                    second.target = None
                    check(1)
                    second.target = holder.uid
                    check(2)
                    sim.die(second, holder)
                    check(1)

    def test_gargoyle_converts_resists_as_summon_changes_target(self):
        gear = ['DA_Bodyguard19_Emblem', 'DA_GargoyleStoneplate']
        sim = Combat([[spec('DA_Taric19', items=gear)], [spec('DA_Ashe19')]], traits=False)
        holder, enemy = sim.units
        ad, ap = holder.stat('ad'), holder.stat('ap')
        sim.summon(enemy, 'Bear')
        summon = sim.units[-1]
        summon.target = holder.uid
        self.assertAlmostEqual(holder.stat('ad'), ad + .02 * holder.base_ad)
        self.assertAlmostEqual(holder.stat('ap'), ap + 2)
        summon.target = None
        self.assertAlmostEqual(holder.stat('ad'), ad)
        self.assertAlmostEqual(holder.stat('ap'), ap)

    def test_lich_bane_charges_per_copy(self):
        sim, u, enemy = duel('DA_Artifact_LichBane')
        items.on_cast(sim, u)
        for _ in range(2):
            items.on_attack(sim, u, enemy)
        self.assertEqual(damage(sim, enemy, 'item'), [175, 175])

    def test_dawncore_never_increases_non_mana_resources(self):
        for champ, cost in [('DA_Olaf19', 0), ('DA_Jhin19', 4), ('DA_Gnar19', 3)]:
            with self.subTest(champ=champ):
                sim = Combat([[spec(champ, items=['DA_Artifact_Dawncore'])], [spec()]], traits=False)
                u = sim.units[0]
                self.assertEqual(u.stat('max_mana'), cost)
                items.on_cast(sim, u)
                self.assertEqual(u.stat('max_mana'), cost)

    def test_prodigy_uses_mana_spent_before_dawncore_discount(self):
        pair = ['DA_Artifact_Dawncore', 'DA_Prodigy19_Emblem']
        for order in (pair, pair[::-1]):
            with self.subTest(items=order):
                sim = Combat([[spec('DA_Taric19', items=order)], [spec()]], traits=False)
                u = sim.units[0]
                start = u.stat('max_hp')
                self.assertEqual(u.stat('max_mana'), 80)
                items.on_cast(sim, u)
                self.assertAlmostEqual(u.stat('max_hp'), start * (1 + .01 * 80 / 15))
                self.assertEqual(u.stat('max_mana'), 76)
                for _ in range(40):
                    items.on_cast(sim, u)
                self.assertEqual(u.stat('max_mana'), 15)

    def test_gloves_cannot_overfill_equipment(self):
        for bad in (['DA_ThiefsGloves', 'DA_Bloodthirster'],
                    ['DA_ThiefsGloves', 'DA_ThiefsGlovesRadiant', 'DA_Bloodthirster']):
            with self.subTest(items=bad), self.assertRaises(ValueError):
                items.resolve(bad)
