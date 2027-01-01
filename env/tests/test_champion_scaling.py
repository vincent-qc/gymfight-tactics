"""Secondary effects and boundaries beyond the roster-wide scaling audit."""

import heapq
import unittest

from env.combat.behavior import value
from env.combat.engine import Combat
from env.tests.test_combat import spec
from env.tests.test_mechanics import advance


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
    def test_bard_wave_keeps_launch_order_and_travels_between_hex_rings(self):
        for side in (0, 1):
            with self.subTest(side=side):
                team = [spec("DA_Bard19", pos=[3, 3])]
                enemies = [spec(pos=[3, 3]), spec(pos=[0, 3]), spec(pos=[0, 2])]
                sim = Combat([team, enemies] if not side else [enemies, team], traits=False)
                bard, = sim.living(side)
                rear, left, right = sim.enemies(bard)
                for unit in sim.units:
                    unit.next_action = 10
                sim.invoke(bard, "on_cast", left)
                self.assertEqual(hits(sim), [265, 265 * .7])
                rear.pos = (2, 3) if side == 0 else (5, 3)
                advance(sim, .45)
                self.assertEqual(len(hits(sim)), 2)
                advance(sim, .5)
                packets = [e for e in sim.events if e["kind"] == "damage"]
                self.assertEqual([(e["target"], e["t"]) for e in packets],
                                 [(left.uid, 0), (right.uid, 0), (rear.uid, .5)])
                self.assertAlmostEqual(hits(sim)[-1], 265 * .7 ** 2)

    def test_bard_wave_skips_a_dead_target_without_reassigning_damage(self):
        enemies = [spec(pos=[row, 3]) for row in (0, 1, 3)]
        sim = Combat([[spec("DA_Bard19")], enemies], traits=False)
        bard, front, middle, rear = sim.units
        sim.invoke(bard, "on_cast", front)
        sim.damage(bard, middle, 10000, "true")
        self.assertFalse(middle.alive)
        sim.events.clear()
        drain(sim)
        self.assertEqual([e["target"] for e in sim.events if e["kind"] == "damage"], [rear.uid])
        self.assertAlmostEqual(hits(sim)[0], 265 * .7 ** 2)

    def test_bard_horn_cast_queues_no_wave(self):
        bard = spec("DA_Bard19", items=["DA_Bard19_UniqueItem"])
        sim = Combat([[bard], [spec(), spec(pos=[3, 3])]], traits=False)
        sim.invoke(sim.units[0], "on_cast", sim.units[1])
        drain(sim)
        self.assertEqual([e["xp"] for e in sim.events if e["kind"] == "economy_cast"], [1])
        self.assertFalse(hits(sim))

    def test_spell_aim_skips_hidden_enemies_but_allows_attack_only_protection(self):
        for name in ("Zoe", "Elise", "Galio"):
            for hidden in (True, False):
                for side in (0, 1):
                    with self.subTest(champion=name, hidden=hidden, side=side):
                        caster = spec("DA_" + name + "19", pos=[3, 0])
                        team = [spec("DA_Taric19", 3, pos=[0, 6]),
                                spec("DA_Ashe19", items=["DA_EdgeOfNight"], pos=[3, 0])]
                        sim = Combat([team, [caster]] if side else [[caster], team], traits=False)
                        actor, = sim.living(side)
                        tank, carry = sim.living(1 - side)
                        sim.damage(carry, actor, 10, "true")
                        if hidden:
                            sim.damage(actor, carry, .7 * carry.hp, "true")
                        else:
                            sim.cc(carry, "attack_untargetable", 2)
                        before = len(sim.events)
                        sim.invoke(actor, "on_cast", tank)
                        expected = tank if hidden else carry
                        events = sim.events[before:]
                        self.assertEqual([e["target"] for e in events if e["kind"] == "damage"], [expected.uid])
                        if name != "Zoe":
                            self.assertGreater(expected.status["stun"], sim.t)
                        if name != "Galio":
                            collision, = [e for e in events if e["kind"] == "projectile_collision"]
                            self.assertEqual(collision["aimed_target"], expected.uid)

    def test_viego_final_assist_grants_sword_before_combat_ends(self):
        for side in (0, 1):
            for seed in (0, 1):
                with self.subTest(side=side, seed=seed):
                    team = [dict(spec("DA_Viego19"), state={"takedowns": 7}),
                            spec("DA_Jhin19", 2, pos=[3, 3])]
                    boards = [team, [spec("DA_Taric19")]]
                    sim = Combat(boards if side == 0 else boards[::-1], seed=seed)
                    viego, jhin = sim.living(side)
                    result = sim.run()
                    self.assertGreater(viego.damage, 0)
                    self.assertEqual([e["source"] for e in result["events"] if e["kind"] == "death"],
                                     [jhin.uid])
                    final = next(u for u in result["survivors"] if u["id"] == viego.uid)
                    state = final["mechanics"]["champion"]
                    self.assertEqual(state["takedowns"], 8)
                    self.assertEqual(state["permanent_swords"], 1)

    def test_viego_one_credit_per_defeated_enemy_he_helped_kill(self):
        enemies = [spec("DA_Taric19", pos=[0, i]) for i in range(3)]
        sim = Combat([[spec("DA_Viego19"), spec("DA_Jhin19", pos=[3, 3])], enemies])
        viego, jhin, first, second, third = sim.units
        sim.damage(viego, first, 10000, "true")
        sim.damage(jhin, second, 10000, "true")
        self.assertEqual(viego.champion_state["takedowns"], 1)
        sim.damage(viego, third, 1)
        sim.damage(viego, third, 1)
        sim.damage(jhin, third, 10000, "true")
        self.assertEqual(viego.champion_state["takedowns"], 2)

    def test_health_grants_preserve_missing_hp_without_healing(self):
        for name, base in (("Swain", 220), ("Elise", 280), ("Renekton", 180),
                           ("Shyvana", 250), ("Tibbers", 300), ("Lulu", 175)):
            for mode in ("wound", "overtime", "amplified"):
                with self.subTest(name=name, mode=mode):
                    gear = ["DA_Crownguard", "DA_WarmogsArmor"] if mode == "amplified" else []
                    sim = Combat([[spec("DA_" + name + "19", items=gear)], [spec()]], traits=False)
                    u, enemy = sim.units
                    if mode == "wound":
                        sim.cc(u, "wound", 5, enemy)
                    if mode == "overtime":
                        sim.t = 37
                    before = u.stat("max_hp")
                    u.hp = before * .2
                    if name in ("Shyvana", "Tibbers"):
                        sim.invoke(u, "on_tick", sim.dt)
                    else:
                        u.casts = 2 if name == "Lulu" else 1
                        sim.invoke(u, "on_cast", enemy)
                    scale = 1 if name in ("Shyvana", "Tibbers") else u.stat("ap") / 100
                    gain = base * scale * u.health_multiplier()
                    self.assertAlmostEqual(u.stat("max_hp"), before + gain)
                    self.assertAlmostEqual(u.hp, before * .2 + gain)
                    self.assertEqual(u.kernel_state.get("healing_received", 0), 0)
                    self.assertFalse(any(e["kind"] == "heal" for e in sim.events))

    def test_wild_growth_scales_on_the_recipient_and_expires_at_five_seconds(self):
        team = [spec("DA_Lulu19", pos=[3, 3]), spec("DA_Sett19")]
        sim = Combat([team, [spec()]], traits=False, augments=[["DA_GiantAndMighty"], []])
        lulu, sett, enemy = sim.units
        for unit in sim.units:
            unit.next_action = 10
        before = sett.stat("max_hp")
        sett.hp -= 10
        sim.cc(sett, "wound", 6, enemy)
        lulu.casts = 2
        sim.invoke(lulu, "on_cast", enemy)
        gain = 175 * 1.10 * 1.30
        self.assertAlmostEqual(sett.hp, before - 10 + gain)
        advance(sim, 4.95)
        self.assertAlmostEqual(sett.stat("max_hp"), before + gain)
        advance(sim, 5)
        self.assertAlmostEqual(sett.stat("max_hp"), before)
        self.assertAlmostEqual(sett.hp, before)

    def test_recasts_after_transformation_still_receive_wound_penalty(self):
        for name, heal in (("Swain", 275), ("Elise", 230)):
            with self.subTest(name=name):
                sim, u, enemy = duel(name)
                u.hp = 1
                sim.cc(u, "wound", 5, enemy)
                sim.invoke(u, "on_cast", enemy)
                hp, cap = u.hp, u.stat("max_hp")
                sim.invoke(u, "on_cast", enemy)
                self.assertEqual(u.stat("max_hp"), cap)
                self.assertAlmostEqual(u.hp - hp, heal * 1.5 * .67)
                self.assertAlmostEqual(u.kernel_state["healing_received"], u.hp - hp)

    def test_whimsy_decays_at_elapsed_seconds_even_on_coarse_steps(self):
        for dt in (.05, .08, .24):
            with self.subTest(dt=dt):
                sim = Combat([[spec("DA_Lulu19")], [spec()]], dt=dt, traits=False)
                u, target = sim.units
                u.next_action = target.next_action = 10
                initial = u.stat("as")
                u.casts = 1
                sim.invoke(u, "on_cast", target)
                while sim.t < 5.3:
                    remaining = max(0, 5 - int(sim.t))
                    self.assertAlmostEqual(u.stat("as") - initial, .8 * u.base_as * remaining / 5,
                                           msg=f"time={sim.t}")
                    sim.step()

    def test_whimsy_onhit_expires_at_the_five_second_boundary(self):
        sim, u, target = duel("Lulu")
        sim.t = .56
        u.casts = 1
        sim.invoke(u, "on_cast", target)
        for sim.t in (5.55, 5.56):
            sim.resolve_attack(u, target, u.attack_generation)
        self.assertEqual([e["t"] for e in sim.events if e.get("label") == "lulu_onhit"], [5.55])

    def test_garen_heal_scales_with_health_and_star_specific_ap(self):
        for star, heal_ap in enumerate((375, 435, 1500), 1):
            for ap in (100, 150):
                with self.subTest(star=star, ap=ap):
                    sim, u, v = duel("Garen", star)
                    u.stats["ap"] = ap
                    u.hp = 1
                    sim.invoke(u, "on_cast_committed", v)
                    drain(sim)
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

    def test_mundo_pumped_up_stays_active_with_base_health_items(self):
        gear = ['DA_BrambleVest', 'DA_DragonsClaw', 'DA_SunfireCape']
        for timed in (False, True):
            with self.subTest(timed=timed):
                start = gear[:2] if timed else gear
                events = [dict(t=.05, unit='0:0', before=start, after=gear)] if timed else []
                boards = [[spec('DA_DrMundo19', 2, start)], [spec('DA_Ashe19', pos=[3, 0])]]
                sim = Combat(boards, item_events=events)
                unit = sim.units[0]
                self.assertEqual(unit.champion_state['pumped'], not timed)
                expected = (2340 * 1.23 + 150) * 1.25
                for _ in range(6):
                    sim.step()
                    self.assertTrue(unit.champion_state['pumped'])
                    self.assertAlmostEqual(unit.stat('max_hp'), expected)
                    self.assertAlmostEqual(unit.hp + sim.units[1].damage, expected)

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
        elif name in ("Garen", "Zac"):
            sim.invoke(u, "on_cast_committed", v)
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


class HealingPulseTests(unittest.TestCase):
    def cast(self, champion, star):
        sim = Combat([[spec(f"DA_{champion}19", star)], [spec()]], traits=False)
        caster, target = sim.units
        caster.hp = 1
        caster.next_action = target.next_action = 10
        hook = "on_cast_committed" if champion == "Zac" else "on_cast"
        sim.invoke(caster, hook, target)
        return sim

    def heals(self, sim):
        while sim.t < 5.25:
            sim.step()
        return [e for e in sim.events if e["kind"] == "heal"]

    def test_gragas_quarter_second_healing_and_kda_bonus(self):
        for star, per_second in enumerate((74, 94.2, 126.56 * 1.12), 1):
            with self.subTest(star=star):
                sim = self.cast("Gragas", star)
                heals = self.heals(sim)
                self.assertEqual([e["t"] for e in heals], [i / 4 for i in range(1, 21)])
                for event in heals:
                    self.assertAlmostEqual(event["amount"], per_second / 4, places=4)
                self.assertAlmostEqual(sim.units[0].hp - 1, 5 * per_second)

    def test_zac_initial_heal_and_remaining_charge(self):
        for star, total in enumerate((631, 805.8, 2005.44), 1):
            with self.subTest(star=star):
                sim = self.cast("Zac", star)
                self.assertAlmostEqual(sim.units[0].hp - 1, total * 0.4)
                ticks = 4 if star == 3 else 8
                heals = self.heals(sim)
                self.assertEqual([e["t"] for e in heals], [i / 4 for i in range(ticks + 1)])
                for event in heals[1:]:
                    self.assertAlmostEqual(event["amount"], total * 0.6 / ticks, places=4)
                self.assertAlmostEqual(sim.units[0].hp - 1, total)

    def test_death_stops_remaining_pulses(self):
        for champion in ("Gragas", "Zac"):
            with self.subTest(champion=champion):
                sim = self.cast(champion, 1)
                caster, target = sim.units
                while sim.t < 0.25:
                    sim.step()
                sim.damage(target, caster, 1e6, "true")
                expected = [0, 0.25] if champion == "Zac" else [0.25]
                self.assertEqual([e["t"] for e in self.heals(sim)], expected)
                self.assertFalse(caster.alive)

    def test_zac_impact_radius_and_knockup_by_star(self):
        for star, radius, seconds in ((1, 1, 0.5), (2, 1, 0.5), (3, 2, 4)):
            with self.subTest(star=star):
                enemies = [spec("DA_Garen19", 3, pos=[0, col]) for col in range(4)]
                sim = Combat([[spec("DA_Zac19", star)], enemies], traits=False)
                caster, *targets = sim.units
                sim.invoke(caster, "on_cast", targets[0])
                for distance, unit in enumerate(targets):
                    with self.subTest(distance=distance):
                        hit = distance <= radius
                        self.assertEqual(unit.hp < unit.base_hp, hit)
                        self.assertEqual(unit.status.get("stun"), seconds if hit else None)

    def test_zac_impact_damages_cc_immune_target_without_stunning(self):
        sim = Combat([[spec("DA_Zac19", 3)], [spec("DA_Garen19", 3)]], traits=False)
        caster, target = sim.units
        sim.cc(target, "immune", 5)
        sim.invoke(caster, "on_cast", target)
        self.assertLess(target.hp, target.base_hp)
        self.assertNotIn("stun", target.status)


class GarenHealingTests(unittest.TestCase):
    def start(self, star=1, dt=.05):
        sim = Combat([[spec('DA_Garen19', star)], [spec('DA_Alistar19', 3)]],
                     traits=False, dt=dt)
        garen, enemy = sim.units
        enemy.next_action = 100
        garen.hp = 1
        garen.mana = garen.stat('max_mana')
        sim.step()
        return sim, garen, enemy

    def test_healing_precedes_wave_without_shortening_lock(self):
        for star, ap in enumerate((375, 435, 1500), 1):
            with self.subTest(star=star):
                sim, garen, enemy = self.start(star)
                start = sim.t
                total = ap + .12 * garen.stat('max_hp')
                self.assertAlmostEqual(garen.hp - 1, .30 * total)
                self.assertAlmostEqual(garen.mana_locked_until, start + 1.75)
                self.assertAlmostEqual(garen.next_action, start + 1.75)
                advance(sim, start + .45)
                self.assertGreater(garen.hp - 1, .30 * total)
                self.assertLess(garen.hp - 1, total)
                advance(sim, start + .9)
                self.assertAlmostEqual(garen.hp - 1, total)
                self.assertEqual(enemy.hp, enemy.stat('max_hp'))
                advance(sim, start + 1.75)
                self.assertLess(enemy.hp, enemy.stat('max_hp'))
                self.assertAlmostEqual(garen.hp - 1, total)
                self.assertAlmostEqual(enemy.status['weaken'], start + 1.75 + 4)

    def test_pending_heals_stop_on_death(self):
        sim, garen, enemy = self.start()
        sim.execute(enemy, garen)
        advance(sim, 2)
        self.assertEqual(garen.hp, 0)
        self.assertEqual(len([e for e in sim.events if e['kind'] == 'heal']), 1)
        self.assertEqual(enemy.hp, enemy.stat('max_hp'))


class YorickZoneTests(unittest.TestCase):
    def cast(self, star=1):
        sim = Combat([[spec("DA_Yorick19", star)], [spec("DA_Garen19", 3)]], traits=False)
        caster, target = sim.units
        caster.hp = 1
        target.hp = target.stats["max_hp"] = 100000
        sim.invoke(caster, "on_cast", target)
        return sim, caster, target

    def test_zone_damage_includes_partial_last_interval_before_finale(self):
        for star, (dps, finale) in enumerate(((25, 100), (40, 150), (1250, 2400)), 1):
            with self.subTest(star=star):
                sim, caster, target = self.cast(star)
                drain(sim)
                hits = [e for e in sim.events if e["kind"] == "damage"]
                self.assertEqual([e["t"] for e in hits],
                                 [i / 4 for i in range(1, 11)] + [2.556, 2.556])
                raw = [e["calculation"]["raw"] for e in hits]
                for amount in raw[:10]:
                    self.assertAlmostEqual(amount, dps / 4)
                self.assertAlmostEqual(raw[-2], dps * 0.056)
                self.assertAlmostEqual(raw[-1], finale)
                self.assertAlmostEqual(sum(raw), dps * 2.556 + finale)
                self.assertAlmostEqual(target.status["slow"], 6.556)

    def test_heal_is_split_over_full_window(self):
        for star, total in enumerate((579, 752.2, 1836.96), 1):
            with self.subTest(star=star):
                sim, caster, _ = self.cast(star)
                self.assertAlmostEqual(caster.hp - 1, 0.4 * total)
                drain(sim)
                heals = [e for e in sim.events if e["kind"] == "heal"]
                self.assertEqual([e["t"] for e in heals], [i / 4 for i in range(11)] + [2.556])
                for event in heals[1:-1]:
                    self.assertAlmostEqual(event["amount"], total * 0.6 * 0.25 / 2.556, places=4)
                self.assertAlmostEqual(caster.hp - 1, total)

    def test_death_cancels_zone_and_finale(self):
        sim, caster, target = self.cast()
        sim.later(0.3, lambda: sim.die(caster, target))
        drain(sim)
        self.assertEqual([e["t"] for e in sim.events if e["kind"] == "heal"], [0, 0.25])
        self.assertEqual([e["t"] for e in sim.events if e["kind"] == "damage"], [0.25])
        self.assertNotIn("slow", target.status)


class StormAndSwainTests(unittest.TestCase):
    def test_storm_starts_once_and_splits_45_seconds_of_damage(self):
        for star, casts, total in ((1, 4, 1950), (2, 4, 3000), (3, 1, 9000)):
            with self.subTest(star=star):
                sim, caster, target = duel("Janna", star)
                for count in range(1, casts + 2):
                    caster.casts = count
                    sim.invoke(caster, "on_cast", target)
                    self.assertEqual(bool(caster.champion_state.get("heavens_gale")),
                                     caster.casts >= casts)
                drain(sim)
                storm = [e for e in sim.events if e["kind"] == "damage" and e["t"] > 0]
                self.assertEqual([e["t"] for e in storm], [i / 2 for i in range(1, 91)])
                for hit in storm:
                    self.assertAlmostEqual(hit["calculation"]["raw"], total * 1.5 / 90)

    def test_demon_form_recast_adds_damage_without_restarting_pulses(self):
        for star, base, bonus in ((1, 20, 5), (2, 30, 8), (3, 48, 12)):
            with self.subTest(star=star):
                sim, caster, target = duel("Swain", star)
                caster.next_action = target.next_action = 10
                advance(sim, .15)
                sim.invoke(caster, "on_cast", target)
                advance(sim, .9)
                sim.invoke(caster, "on_cast", target)
                advance(sim, 2.15)
                pulses = [e for e in sim.events if e.get("label") == "passive"]
                self.assertEqual([e["t"] for e in pulses], [.65, 1.15, 1.65, 2.15])
                for i, pulse in enumerate(pulses):
                    self.assertAlmostEqual(pulse["calculation"]["raw"],
                                           (base + (bonus if i else 0)) * 1.5 / 2)

    def test_demon_form_waits_half_second_from_cast_effect(self):
        sim, caster, target = duel("Swain")
        caster.mana = caster.stat("max_mana")
        target.next_action = 10
        advance(sim, 2)
        effect = next(e["t"] for e in sim.events if e["kind"] == "cast_effect")
        pulses = [e["t"] for e in sim.events if e.get("label") == "passive"]
        self.assertEqual(pulses, [effect + .5, effect + 1])
