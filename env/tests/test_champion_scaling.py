"""Secondary effects and boundaries beyond the roster-wide scaling audit."""

import heapq
import unittest

from env.combat.behavior import value
from env.combat.engine import Combat
from env.tests.test_combat import spec


def duel(champion, star=1):
    sim = Combat([[spec("DA_" + champion + "19", star)], [spec()]], traits=False)
    caster, target = sim.units
    caster.stats.update(crit=0, ap=150, ad=caster.base_ad * 1.25)
    target.stats.update(max_hp=1e8, armor=0, mr=0, durability=0)
    target.hp = 1e8
    sim.events.clear()
    return sim, caster, target


def hits(sim):
    return [
        event["calculation"]["raw"] for event in sim.events if event["kind"] == "damage"
    ]


def drain(sim):
    while sim.queue:
        sim.t, _, callback = heapq.heappop(sim.queue)
        callback()


class ChampionScalingTests(unittest.TestCase):
    def test_garen_heal_scales_with_health_and_star_specific_ap(self):
        for star, heal_ap in enumerate((375, 435, 1500), 1):
            for ap in (100, 150):
                with self.subTest(star=star, ap=ap):
                    sim, u, v = duel("Garen", star)
                    u.stats["ap"] = ap
                    u.hp = 1
                    sim.invoke(u, "on_cast", v)
                    expected = 0.12 * u.stat("max_hp") + heal_ap * ap / 100
                    self.assertAlmostEqual(u.hp - 1, expected)

    def test_percentages_apply_after_both_terms(self):
        for star in range(1, 4):
            for champion, factors in (("AkaliKDA", [3.25]), ("LeeSin", [1.35, 2.25])):
                sim, u, v = duel(champion, star)
                u.casts = 3
                sim.invoke(u, "on_cast", v)
                damage = hits(sim)
                for i, factor in enumerate(factors, 1):
                    self.assertAlmostEqual(damage[i], factor * damage[0])
            _, u, _ = duel("Aphelios", star)
            primary, secondary = u.module.PLAN["cast"]
            self.assertAlmostEqual(
                value(u, secondary), value(u, primary) * (0.15 if star < 3 else 1)
            )

    def test_jinx_whole_bonus_speed_increments(self):
        for fraction, count in [
            (0, 16),
            (0.3499, 16),
            (0.35, 17),
            (0.70, 18),
            (0.8, 18),
        ]:
            sim, u, v = duel("Jinx")
            u.stats["as"] = u.base_as * (1 + fraction)
            sim.invoke(u, "on_cast", v)
            drain(sim)
            self.assertEqual(len(hits(sim)), count)
            for raw in hits(sim):
                self.assertAlmostEqual(raw, 45 * 1.25 + 6 * 1.5)

    def test_ashe_and_lulu_speed_at_increased_ap(self):
        for champion, expected in (("Ashe", 0.60), ("Lulu", 0.35 + 0.65 * 1.5)):
            sim, u, v = duel(champion, 3)
            start = u.stat("as")
            u.casts = 1
            sim.invoke(u, "on_cast", v)
            self.assertAlmostEqual(u.stat("as") - start, u.base_as * expected)

    def test_mundo_threshold_hp_multiplier_and_no_double_count(self):
        sim, u, v = duel("DrMundo")
        u.stats["max_hp"] = 2400
        u.items_state["hp_multiplier"] = 1.25
        u.hp = 3000
        for _ in range(2):
            sim.invoke(u, "on_tick", 0.05)
        self.assertEqual(u.stat("max_hp"), 3750)
        self.assertEqual(u.hp, 3750)
        sim.invoke(u, "on_attack", v)
        self.assertEqual(hits(sim), [50 + 0.03 * 3750])
        u.stats["max_hp"] -= 1
        sim.invoke(u, "on_tick", 0.05)
        self.assertFalse(u.champion_state["pumped"])
        self.assertAlmostEqual(u.stat("max_hp"), 2399 * 1.25)

    def test_mundo_three_star_radius_duration_and_total(self):
        sim, u, v = duel("DrMundo", 3)
        self.assertAlmostEqual(u.stat("max_hp"), 1300 * 1.8**2 * 4)
        v.pos = (7, 3)
        sim.invoke(u, "on_attack", v)
        self.assertAlmostEqual(hits(sim)[0], u.stat("max_hp") + 1000)
        sim.invoke(u, "on_cast", v)
        drain(sim)
        self.assertEqual(sim.t, 3.5)
        self.assertAlmostEqual(
            sum(hits(sim)[1:]), 3.5 * (u.stat("max_hp") * 0.04 + 50 * 1.5)
        )

    def test_ksante_heartsteel_uses_current_resistances(self):
        for star, ratio in enumerate([0.5, 0.75, 1.2], 1):
            sim, u, v = duel("KSante", star)
            u.champion_state["heartsteel_upgraded"] = True
            u.stats.update(armor=80, mr=45)
            sim.invoke(u, "on_attack", v)
            self.assertAlmostEqual(hits(sim)[0], 125 * ratio)

    def test_per_star_stuns(self):
        for name, durations in [
            ("Amumu", [1.25, 1.5, 1.75]),
            ("Alistar", [1.5, 1.75, 8]),
            ("LeeSin", [1, 1, 10]),
        ]:
            for star, duration in enumerate(durations, 1):
                sim, u, v = duel(name, star)
                u.casts = 1
                sim.invoke(u, "on_cast", v)
                self.assertAlmostEqual(v.status["stun"], duration)

    def test_three_star_effect_counts(self):
        sim, u, v = duel("Leona", 3)
        sim.invoke(u, "on_cast", v)
        self.assertEqual(len(hits(sim)), 25)
        sim, u, v = duel("Janna", 3)
        u.casts = 1
        sim.invoke(u, "on_cast", v)
        self.assertTrue(u.champion_state["heavens_gale"])
        drain(sim)
        self.assertAlmostEqual(sum(hits(sim)[1:]), 9000 * 1.5)
        sim, u, v = duel("Nunu", 3)
        self.assertEqual(u.stat("mana_regen"), 40)
        sim, u, v = duel("Gwen", 3)
        u.mana = 0
        sim.invoke(u, "on_cast", v)
        self.assertEqual(u.mana, 100)
        sim, u, v = duel("Aphelios", 3)
        u.attacks = 4
        u.champion_state["chakrams"] = 14
        sim.invoke(u, "on_attack", v)
        self.assertAlmostEqual(u.stat("ad"), 6.25 * u.base_ad)

    def test_true_damage_akali_bomb_includes_distant_enemy_at_three_stars(self):
        for star in (2, 3):
            sim = Combat(
                [[spec("DA_Akali_TrueDamage19", star)], [spec(), spec(pos=[3, 3])]],
                traits=False,
            )
            u, near, far = sim.units
            for enemy in (near, far):
                enemy.hp = enemy.stats["max_hp"] = 1e8
            sim.invoke(u, "on_cast", near)
            self.assertEqual(far.hp < 1e8, star == 3)


class PublishedCalculationTests(unittest.TestCase):
    """Check the remaining compound display values in the pinned export.

    For stat-dependent tooltips the export holds base HP and defenses fixed
    while varying spell rank. Observe heals before missing-HP caps, and damage
    before mitigation. Isolate conditional effects by activating their state.
    """

    @classmethod
    def setUpClass(cls):
        import json

        from env.combat.engine import CHAMPIONS
        from env.lib.paths import ASSETS

        units = json.loads((ASSETS / "sources/units.data.json").read_text())
        cls.values = {
            cid[3:-2]: {
                x["label"]: x["value"][:3]
                for x in units[info["source_id"]]["ability"]["calculations"].values()
                if not (
                    "scaleAD" in str(x["formula"]) and "scaleAP" in str(x["formula"])
                )
            }
            for cid, info in CHAMPIONS.items()
        }

        # Apply Riot 19.2 to the original fixed-health display fixtures.
        cls.values["Aphelios"]["Bolt Damage"] = [56.25, 84.75, 8000 + 300]
        cls.values["DrMundo"]["Heal"] = [450 + 1300*.12, 550 + 1300*.12, 4300]
        cls.values["Garen"]["Heal"][2] = 1500 + 1300*.12
        cls.values["Gragas"]["Heal"] = [v + 950*.02 for v in (55,60,65)]
        cls.values["Tristana"]["Final Damage"] = [2*(ad+ap) for ad,ap in ((140,15),(210,20),(315,30))]
        cls.values["Yorick"]["Heal"][2] = 1500 + 104
        cls.values["Zac"]["Heal"][2] = 1500 + 156

    def test_other_published_calculations(self):
        for name, labels in self.values.items():
            if not labels:
                continue
            for star in (1, 2, 3):
                with self.subTest(champion=name, star=star):
                    result = self.observe(name, star)
                    self.assertEqual(result.keys(), labels.keys())
                    for label, values in labels.items():
                        self.assertAlmostEqual(
                            result[label], values[star - 1], msg=label
                        )

    def observe(self, name, star):
        from unittest.mock import Mock

        sim, u, v = duel(name, star)
        u.stats.update(
            ad=u.base_ad, ap=100, max_hp=u.definition["base_stats"]["health"]
        )
        # Match the stat inputs used for the published displays only. Other
        # tests exercise actual star HP, Sett's passive and Shyvana's override.
        if name == "Sett":
            u.kernel_state["augment_champion_hp_multiplier"] = 1
        if name == "Shyvana":
            # The export's zero-HP placeholder displays 10% of 100.
            u.stats["max_hp"] = 100
        if name == "Renekton":
            # Compare the spin at 950 HP after the cast's health gain.
            u.stats["max_hp"] -= [180, 230, 325][star - 1]
        u.hp = u.stat("max_hp")
        u.casts = u.attacks = 3
        sim.heal = Mock(return_value=0)
        sim.shield = Mock()
        speed = u.stat("as")
        if name == "Kennen":
            return {
                "Damage Reduction": 100 - u.module.modify_incoming_damage(sim, u, 100)
            }
        if name == "Pyke":
            boundary = self.values[name]["Execute Threshold"][star - 1]
            for offset in (0.0001, -0.0001):
                v.hp = v.stat("max_hp") * (boundary + offset)
                sim.invoke(u, "on_tick", 0.05)
                self.assertEqual(
                    any(e["kind"] == "damage" for e in sim.events), offset < 0
                )
            return {"Execute Threshold": boundary}
        if name == "Gragas":
            return {
                "Heal": value(u, u.module.PLAN["cast"][0]),
                "Bonus Damage": value(u, u.module.PLAN["cast"][1]),
            }
        if name == "Aphelios":
            return {"Bolt Damage": value(u, u.module.PLAN["cast"][1])}
        if name == "KSante":
            u.champion_state["heartsteel_upgraded"] = True
        if name in ("Ezreal", "Varus", "Qiyana"):
            from env.combat.engine import Unit

            extra = Unit(spec(pos=[0, 2]), 1, "1:1")
            extra.hp = extra.stats["max_hp"] = 1e8
            sim.units.append(extra)
            v.pos, extra.pos = (5, 3), (4, 3)
        if name == "Senna":
            u.champion_state["senna_mark:" + v.uid] = True
        if name in ("Gnar", "KSante", "Olaf"):
            sim.invoke(u, "on_attack", v)
        elif name == "Zac":
            sim.invoke(u, "on_cast_start", v)
        else:
            sim.invoke(u, "on_cast", v)
        if name == "Nunu":
            sim.invoke(u, "on_tick", 1)
        if name == "Vayne":
            return {"Durability": u.stat("durability")}
        if name in ("Gnar", "Ashe", "Lulu"):
            return {
                "Attack Speed": (u.stat("as") - speed) / u.base_as + int(name == "Gnar")
            }
        drain(sim)
        amounts = hits(sim)
        if name == "LeeSin":
            return {"Spin Damage": amounts[1], "Punch Damage": amounts[2]}
        if name == "AkaliKDA":
            return {"Ignite Damage": amounts[1]}
        if name in ("Varus", "Qiyana", "Ezreal"):
            return {"Secondary Damage": amounts[1]}
        if name == "Rell":
            u.champion_state["form"] = "mounted"
            sim.invoke(u, "on_cast", v)
            return {
                "Wave Damage": amounts[0],
                "Slam Center Damage": hits(sim)[-2],
                "Slam Split Damage": hits(sim)[-1],
            }
        result = {}
        if name == "KSante":
            return {"ALL OUT Damage": amounts[0]}
        if name == "Kobuko":
            self.assertEqual(sim.heal.call_count, 8)
            return {"Heal": sim.heal.call_args.args[1]}
        if sim.heal.called and name != "Renekton":
            result["Heal"] = sum(call.args[1] for call in sim.heal.call_args_list)
        if sim.shield.called:
            result["Shield"] = sim.shield.call_args.args[1]
        if name == "DrMundo":
            u.champion_state["pumped"] = True
            sim.invoke(u, "on_attack", v)
            result["Pumped Up Damage"] = hits(sim)[-1]
        if name in ("DrMundo", "Nunu", "Renekton", "Sett"):
            result["Damage"] = amounts[0]
        if name == "Senna":
            result["Detonation Damage"] = amounts[0]
        if name == "Tristana":
            result["Final Damage"] = amounts[-1]
        return result
