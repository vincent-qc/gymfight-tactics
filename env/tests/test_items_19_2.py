"""Patch 19.2 item effects on live units, including previously missing stat aliases."""
import unittest

from env.combat import items
from env.combat.engine import Combat
from env.game.inventory import Inventory
from env.game.state import Piece, Player
from env.tests.test_combat import spec
from env.tests.test_mechanics import damage


def duel(item, stage=2, champion="DA_Taric19"):
    return Combat([[spec(champion, items=[item])], [spec("DA_Alistar19", 3)]],
                  stage=stage, traits=False)


class ItemPatchTests(unittest.TestCase):
    def test_edge_of_night_cleanses_only_external_disarm(self):
        for item in ("DA_EdgeOfNight", "DA_EdgeOfNightRadiant"):
            for champion in ("DA_Sona19", "DA_Nunu19", "DA_Ashe19"):
                with self.subTest(item=item, champion=champion):
                    sim = duel(item, champion=champion)
                    holder, enemy = sim.units
                    intrinsic = champion != "DA_Ashe19"
                    if not intrinsic:
                        self.assertTrue(sim.cc(holder, "disarm", 5))
                    sim.damage(enemy, holder, holder.hp * .7, "true")
                    self.assertIn("untargetable", holder.status)
                    self.assertEqual("disarm" in holder.status, intrinsic)
                    while sim.t < 2:
                        sim.step()
                    self.assertEqual(holder.attacks == 0, intrinsic)

    def test_static_health_bonuses_use_star_scaled_base(self):
        for star in (1, 2, 3):
            base = 700 * 1.8 ** (star - 1)
            for name, flat, fraction in (("Warmog's Armor", 550, .18),
                                         ("The Indomitable", 500, .15)):
                with self.subTest(star=star, item=name):
                    board = [spec("DA_Taric19", star, [name])]
                    unit = Combat([board, [spec()]], traits=False).units[0]
                    self.assertAlmostEqual(unit.hp, base + flat + base * fraction)

    def test_sett_amplifies_gained_health_once(self):
        for star in (1, 2, 3):
            base = 700 * 1.8 ** (star - 1)
            for traits in (False, True):
                for gear in ([], ["Warmog's Armor"]):
                    with self.subTest(star=star, traits=traits, gear=gear):
                        sim = Combat([[spec(star=star, items=gear)], [spec()]], traits=traits)
                        unit = sim.units[0]
                        bonus = (75 if traits else 0) + (550 + .18 * base if gear else 0)
                        expected = base + 1.3 * bonus
                        self.assertAlmostEqual(unit.hp, expected)
                        sim.buff(unit, 'max_hp', 100)
                        self.assertAlmostEqual(unit.stat('max_hp'), expected + 130)

        # Frontman scales the equipped pool once, before flat team grants.
        for gear, equipped in (([], 700), (['Rock Emblem'], 950), (["Warmog's Armor"], 1376)):
            with self.subTest(items=gear):
                team = [spec(items=gear), spec('DA_Kobuko19', pos=[0, 4])]
                sim = Combat([team, [spec()]])
                sett, kobuko = sim.living(0)
                self.assertEqual(kobuko.hp, 980)
                for fraction in (.15, .25):
                    expected = 700 + 1.3 * (equipped - 700 + 175 + equipped * fraction)
                    self.assertAlmostEqual(sett.stat('max_hp'), expected)
                    if not sett.casts:
                        self.assertAlmostEqual(sett.hp, expected)
                        while sim.t < 20 and not sett.casts:
                            sim.step()
                        self.assertEqual(sett.casts, 1)

    def test_health_percent_does_not_rescale_flat_item_grants(self):
        for item, expected in (('Sunfire Cape', 1206), ('Bramble Vest', 1042),
                               ("Dragon's Claw", 1063), ("Radiant Warmog's Armor", 2552)):
            for order in ([item, 'Steadfast Heart'], ['Steadfast Heart', item]):
                with self.subTest(items=order):
                    tank = spec("DA_Taric19", items=order)
                    unit = Combat([[tank], [spec()]], traits=False).units[0]
                    self.assertAlmostEqual(unit.hp, expected)

    def test_running_wild_grants_full_item_health(self):
        boards = [[spec('DA_Leona19')], [spec('DA_Ashe19')]]
        sim = Combat(boards, seed=1, augments=[['Running Wild'], []])
        leona = sim.units[0]
        self.assertEqual(leona.items, ['DA_WarmogsArmor'])
        self.assertAlmostEqual(leona.hp, 1300 * 1.18 + 550 + 30)
        self.assertAlmostEqual(leona.hp, leona.stat('max_hp'))

    def test_equipping_without_health_change_preserves_small_remainders(self):
        unit = dict(spec('DA_Ashe19', pos=[3, 0]), state={'hp': 1e-14})
        event = dict(t=.05, unit='0:0', before=[], after=['DA_InfinityEdge'])
        sim = Combat([[unit], [spec('DA_Alistar19', pos=[3, 0])]], item_events=[event])
        sim.step()
        self.assertTrue(sim.units[0].alive)
        self.assertEqual(sim.units[0].hp, 1e-14)

    def test_crownguard_legacy_and_patch_names(self):
        for name in ('Prismatic Crownguard', 'Radiant Crownguard'):
            self.assertEqual(items.resolve([name]), ['DA_CrownguardRadiant'])

    def test_prodigy_recipe_id_uses_the_same_mana_cost_as_its_alias(self):
        for cid in ('TFT_Emblem_CHANGEME', 'DA_Prodigy19_Emblem', 'Prodigy Emblem'):
            with self.subTest(item=cid):
                sim = duel(cid)
                u = sim.units[0]
                self.assertEqual(u.hp, u.base_hp + 150)
                u.stats['max_mana'] = 120
                before = u.hp
                items.on_cast(sim, u)
                self.assertAlmostEqual(u.hp, before * 1.08)

    def test_helms_apply_defensive_bonus_to_tank_only(self):
        for cid, bonus, mr in (("DA_AdaptiveHelm", 35, 20), ("DA_AdaptiveHelm_Radiant", 85, 40)):
            for name, extra in (("DA_Taric19", bonus), ("DA_Ashe19", 0)):
                with self.subTest(item=cid, champion=name):
                    unit = duel(cid, champion=name).units[0]
                    self.assertEqual(unit.stat("armor"), unit.definition["base_stats"]["armor"] + extra)
                    self.assertEqual(unit.stat("mr"), unit.definition["base_stats"]["magic_resist"] + mr + extra)

    def test_crafted_stats(self):
        claw = duel("DA_DragonsClaw").units[0]
        self.assertAlmostEqual(claw.hp, claw.base_hp * 1.09)
        radiant = duel("DA_DragonsClawRadiant").units[0]
        self.assertAlmostEqual(radiant.hp, radiant.base_hp * 1.28)
        nashor = duel("DA_NashorsTooth").units[0]
        self.assertAlmostEqual(nashor.stat("as"), nashor.base_as * 1.15)
        heart = duel("DA_SteadfastHeart").units[0]
        self.assertEqual(heart.hp, heart.base_hp + 300)

    def test_artifact_base_stats_and_rfc_damage(self):
        sim = duel("DA_Artifact_RapidFireCannon")
        u, v = sim.units
        self.assertAlmostEqual(u.stat("amp"), .08)
        self.assertAlmostEqual(sim.damage(u, v, 100, "true"), 108)
        armguard = duel("DA_Artifact_SeekersArmguard").units[0]
        for key in ("armor", "mr"):
            self.assertEqual(armguard.stat(key), armguard.definition["base_stats"]["armor" if key == "armor" else "magic_resist"] + 15)
        self.assertAlmostEqual(armguard.stat("vamp"), .25)

    def test_shred_and_shield_conversion(self):
        sim = duel("DA_Artifact_BlightingJewel")
        u, v = sim.units
        before = v.stat("mr")
        sim.damage(u, v, 100, "magic")
        self.assertEqual(v.stat("mr"), before - 2)
        sim = duel("DA_Artifact_ForbiddenIdol")
        u = sim.units[0]
        before = u.stat("max_hp")
        sim.shield(u, 100)
        self.assertEqual(u.stat("max_hp"), before + 50)
        self.assertEqual(sum(n for _, n, *_ in u.shields), 50)

    def test_lich_bane_stage_table_consumed_once(self):
        for stage, value in enumerate((175, 175, 275, 375, 475, 575, 575, 575), start=1):
            with self.subTest(stage=stage):
                sim = duel("DA_Artifact_LichBane", stage)
                u, v = sim.units
                items.on_attack(sim, u, v)
                items.on_cast(sim, u)
                items.on_attack(sim, u, v)
                items.on_attack(sim, u, v)
                self.assertEqual(damage(sim, v, "item"), [value])

    def test_indomitable_unique_in_combat_and_inventory(self):
        cid = "DA_Artifact_TheIndomitable"
        with self.assertRaises(ValueError):
            items.resolve([cid, "The Indomitable"])
        u = Piece("tank", "DA_Taric19", items=[cid])
        p = Player(0)
        self.assertFalse(Inventory().add_equipped(p, u, cid))
        self.assertEqual(p.items, [cid])
        self.assertEqual(u.items, [cid])
        self.assertTrue(Inventory().can_equip(u, "DA_SteadfastHeart"))
        self.assertEqual(items.base_stats(cid)["armor"], 20)

    def test_randuins_aura_only_reaches_neighbors(self):
        cid = "DA_RanduinsOmen"
        sim = Combat([[spec("DA_Taric19", items=[cid]), spec("DA_Ashe19", pos=[0, 4]),
                       spec("DA_Olaf19", pos=[0, 6])], [spec()]], traits=False)
        holder, near, far, enemy = sim.units
        self.assertEqual(holder.hp, holder.base_hp + 150)
        for u, bonus in ((holder, 40), (near, 40), (far, 0), (enemy, 0)):
            for key in ("armor", "mr"):
                self.assertEqual(u.stat(key), u.definition["base_stats"]["armor" if key == "armor" else "magic_resist"] + bonus)
