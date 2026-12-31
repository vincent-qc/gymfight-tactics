"""Set 19 trigger, displacement, multi-target and combat-to-match regressions."""

import unittest
from unittest.mock import patch

from env.combat.engine import Combat
from env.game.combat import captivate_time
from env.game.engine import Match
from env.game.state import Piece
from env.tests.test_combat import spec


def fixture(names, positions, *, traits=False, state=None, dt=0.05):
    if isinstance(names, str):
        names = [names]
    allies = [spec("DA_" + name + "19", pos=[0, i]) for i, name in enumerate(names)]
    if state:
        allies[0]["state"] = state
    sim = Combat(
        [allies, [spec(pos=[0, i]) for i in range(len(positions))]],
        seed=0,
        traits=traits,
        dt=dt,
    )
    u = sim.units[0]
    u.pos = (3, 1)
    for v, pos in zip(sim.enemies(u), positions):
        v.pos = pos
        v.hp = v.stats["max_hp"] = 100000
        v.stats.update(armor=0, mr=0)
    for v in sim.units:
        v.next_action = 100
        v.stats["crit"] = 0
    u.casts = 1
    enemies = sim.enemies(u)
    u.target = enemies[0].uid
    sim.events.clear()
    return sim, u, enemies


def advance(sim, t):
    while sim.t < t - 1e-8:
        sim.step()


def damage(sim, victim, label=None):
    return [
        e["calculation"]["raw"]
        for e in sim.events
        if e["kind"] == "damage"
        and e["target"] == victim.uid
        and (label is None or e["label"] == label)
    ]


def attack(sim, u, v):
    sim.resolve_attack(u, v, u.attack_generation)


class ClassicalTests(unittest.TestCase):
    def test_overlapping_refreshes_death_and_two_enemies(self):
        for dt in (0.05, 0.25):
            s, u, (v, w) = fixture(
                ["Katarina", "Jhin"], [(4, 1), (4, 2)], traits=True, dt=dt
            )
            self.assertAlmostEqual(u.stat("amp"), 0.08)
            before = s.damage(v, u, 100)
            s.cc(v, "captivated", 4, source=u)
            self.assertAlmostEqual(s.damage(v, u, 100), before * 0.9)
            advance(s, 1)
            s.cc(v, "captivated", 4, source=u)
            s.cc(w, "captivated", 8, source=u)
            advance(s, 2)
            s.die(w, u)
            advance(s, 5 - dt)
            self.assertAlmostEqual(u.stat("amp"), 0.08)
            advance(s, 5)
            self.assertAlmostEqual(u.stat("amp"), 0.09)
            self.assertAlmostEqual(s.damage(v, u, 100), before)
            advance(s, 9)
            self.assertEqual(s.captivate_seconds, [6, 0])
            self.assertAlmostEqual(s.units[1].stat("amp"), 0.09)

    def test_inactive_trait_counts_progress_without_damage_reduction(self):
        s, u, (v,) = fixture("Katarina", [(4, 1)], traits=True)
        before = s.damage(v, u, 50)
        s.cc(v, "captivated", 2.33, source=u)
        self.assertAlmostEqual(s.damage(v, u, 50), before)
        advance(s, 3)
        self.assertEqual(s.captivate_seconds, [2.33, 0])
        self.assertEqual(u.stat("amp"), 0)

    def test_rose_heal_and_recruit_are_per_death(self):
        s, u, (v, w) = fixture(
            ["Katarina", "Jhin", "Nasus", "Vladimir", "Samira", "Thresh"],
            [(5, 1), (5, 2)],
            traits=True,
        )
        u.hp = u.stat("max_hp") * 0.4
        for victim in (v, w):
            s.cc(victim, "captivated", 2, source=u)
        with patch.object(s.rng, "random", return_value=0.16):
            s.die(v, u)
            self.assertAlmostEqual(u.hp, u.stat("max_hp") * 0.48)
            self.assertEqual(s.classical_misses, [1, 0])
            s.die(w, u)
            self.assertAlmostEqual(u.hp, u.stat("max_hp") * 0.56)
            self.assertEqual(s.classical_misses, [0, 0])
        recruits = [e for e in s.events if e["kind"] == "classical_recruit"]
        self.assertEqual([e["champion"] for e in recruits], ["DA_Sett19"])
        g = Match(4)
        p = g.players[0]
        replay = {"events": recruits, "snapshots": [{"units": []}]}
        g.consume_combat(p, replay, 0)
        self.assertEqual([v.champion for v in p.units].count("DA_Sett19"), 1)
        self.assertTrue(g.pool.audit(g))

    def test_match_adapter_counts_actual_duration_once(self):
        s, u, (v,) = fixture(["Katarina", "Jhin"], [(3, 2)], traits=True)
        s.invoke(u, "on_cast", v)
        advance(s, 6.5)
        g = Match(3)
        p = g.players[0]
        p.slots[0] = Piece("kat", u.cid)
        p.slots[1] = Piece("jhin", "DA_Jhin19")
        p.progress["captivate_seconds"] = 268.5
        replay = {
            "events": s.events,
            "snapshots": [{"units": [a.snapshot() for a in s.units]}],
        }
        g.consume_combat(p, replay, 0)
        self.assertEqual(p.progress["captivate_seconds"], 275)
        g.check_unlocks(p, post_combat=True)
        self.assertIn("DA_Thresh19", p.unlocked)
        self.assertEqual(captivate_time(replay, 1), 0)
        # Saved event-only replays have no integrated time. Merge overlapping
        # applications and clip by death and end of combat.
        replay = {
            "duration": 5,
            "snapshots": [{"units": []}],
            "events": [
                {
                    "kind": "status",
                    "status": "captivated",
                    "t": 1,
                    "duration": 3,
                    "target": "1:0",
                },
                {
                    "kind": "cc",
                    "status": "captivated",
                    "t": 2,
                    "duration": 7,
                    "target": "1:0",
                },
                {"kind": "death", "t": 3, "target": "1:0"},
                {
                    "kind": "status",
                    "status": "captivated",
                    "t": 4,
                    "duration": 3,
                    "target": "1:1",
                },
            ],
        }
        self.assertEqual(captivate_time(replay, 0), 3)


class AbilityMechanicsTests(unittest.TestCase):
    def test_ksante_open_blocked_and_immune(self):
        for mode in ("free", "blocked", "immune", "edge"):
            s, u, (v, w) = fixture(
                "KSante", [(3, 2), (3, 3) if mode == "blocked" else (7, 6)]
            )
            if mode == "immune":
                s.cc(v, "immune", 4)
            if mode == "edge":
                u.pos, v.pos = (3, 5), (3, 6)
            before = u.pos, v.pos
            s.invoke(u, "on_cast", v)
            self.assertEqual(
                (u.pos, v.pos), ((3, 2), (3, 3)) if mode == "free" else before
            )
            self.assertEqual("stun" in v.status, mode != "immune")
            self.assertEqual("stun" in w.status, mode == "blocked")
            self.assertEqual(len(damage(s, v)), 1)
            self.assertTrue(u.shields)
            self.assertEqual(len({a.pos for a in s.units}), 3)

    def test_ksante_defenses_are_present_before_first_attack(self):
        s, u, (v,) = fixture("KSante", [(3, 2)], state={"heartsteel_upgraded": True})
        self.assertEqual((u.stat("armor"), u.stat("mr")), (75, 75))
        s.invoke(u, "on_attack", v)
        self.assertEqual(damage(s, v), [75])
        s.invoke(u, "on_cast", v)
        self.assertEqual(u.stat("armor"), 75)

    def test_camille_tracks_target_death_not_killer(self):
        for own in (True, False):
            s, u, (v, w, x) = fixture(["Camille", "Jax"], [(3, 2), (3, 5), (6, 6)])
            s.die(x, u)
            self.assertEqual(damage(s, w), [])
            s.die(v, u if own else s.units[1])
            self.assertEqual(damage(s, w), [90])
            self.assertEqual(u.target, w.uid)
            self.assertEqual(u.pos, (3, 4))

    def test_camille_sweep_does_not_hit_behind(self):
        s, u, (v, w, x) = fixture("Camille", [(3, 2), (3, 0), (4, 1)])
        s.invoke(u, "on_cast", v)
        self.assertEqual([len(damage(s, a)) for a in (v, w, x)], [1, 0, 1])

    def test_alune_splits_only_excess_between_nearest_two(self):
        s, u, (v, w, x, y) = fixture("Alune", [(3, 2), (3, 5), (6, 2), (7, 6)])
        v.hp = 15
        s.invoke(u, "on_cast", v)
        self.assertEqual([damage(s, a) for a in (w, x, y)], [[150], [150], []])
        s, u, (v, w) = fixture("Alune", [(3, 2), (7, 6)])
        v.hp = 315
        s.invoke(u, "on_cast", v)
        self.assertEqual(damage(s, w), [])

    def test_alune_lethal_area_hit_and_shield(self):
        s, u, (v, w) = fixture("Alune", [(3, 2), (7, 6)])
        v.hp = 350
        s.shield(v, 100)
        s.invoke(u, "on_cast", v)
        self.assertEqual(damage(s, w), [205])

    def test_graves_dash_cone_and_recast(self):
        s, u, (v, w, x) = fixture("Graves", [(3, 3), (4, 2), (3, 0)])
        starting_as = u.stat("as")
        for _ in range(2):
            s.invoke(u, "on_cast", v)
        self.assertAlmostEqual(u.stat("as"), starting_as + 1.25 * u.base_as)
        attack(s, u, v)
        self.assertEqual(u.pos, (3, 2))
        self.assertTrue(damage(s, w))
        self.assertFalse(damage(s, x))
        self.assertLessEqual(len(damage(s, v)) + len(damage(s, w)), 5)
        attack(s, u, v)
        self.assertAlmostEqual(u.stat("as"), starting_as)
        self.assertFalse(u.champion_state["replace_basic_attack"])

    def test_jhin_fourth_sequence_pierces_in_order(self):
        s, u, (v, w, x, y) = fixture("Jhin", [(3, 2), (3, 3), (3, 5), (5, 2)])
        for _ in range(12):
            attack(s, u, v)
        self.assertFalse(damage(s, w))
        self.assertGreaterEqual(u.stat("range"), 10)
        s.events.clear()
        attack(s, u, v)
        for victim, factor in ((v, 1), (w, 0.4), (x, 0.16)):
            self.assertAlmostEqual(damage(s, victim, "attack")[0], u.base_ad * factor)
        self.assertFalse(damage(s, y))
        for _ in range(3):
            attack(s, u, v)
        self.assertEqual(u.champion_state["violins"], 4)

    def test_jhin_converts_temporary_attack_speed_once(self):
        s, u, _ = fixture("Jhin", [(3, 2)])
        s.buff(u, "as", 0.5 * u.base_as, 1)
        self.assertAlmostEqual(u.stat("ad"), 1.4 * u.base_ad)
        self.assertAlmostEqual(s.attack_speed(u), u.base_as)
        advance(s, 1)
        self.assertAlmostEqual(u.stat("ad"), u.base_ad)

    def test_aurora_blinks_fires_one_line_and_returns(self):
        s, u, vs = fixture("Aurora", [(3, 2), (3, 3), (3, 4), (0, 0), (7, 0)])
        vs[0].hp = 500
        s.invoke(u, "on_cast", vs[0])
        self.assertEqual(u.pos, (3, 1))
        self.assertEqual(
            [e["reason"] for e in s.events if e["kind"] == "move"],
            ["aurora_blink", "aurora_return"],
        )
        self.assertEqual([damage(s, v) for v in vs], [[95], [320], [320], [], []])

    def test_aphelios_splits_at_impacts_not_at_caster(self):
        s, u, vs = fixture("Aphelios", [(3, 2), (3, 3), (3, 4), (3, 5)])
        s.invoke(u, "on_cast", vs[0])
        bolts = [e for e in s.events if e["kind"] == "split_bolt"]
        self.assertEqual(len(bolts), 16)
        self.assertEqual({tuple(b["origin"]) for b in bolts}, {v.pos for v in vs[:3]})
        self.assertEqual([damage(s, v)[0] for v in vs[:3]], [375] * 3)
        self.assertTrue(damage(s, vs[3]))
        for hit in damage(s, vs[3]):
            self.assertAlmostEqual(hit, 56.25)

    def test_yuumi_five_discs_including_transfers(self):
        s, u, (v, w, x) = fixture("Yuumi", [(3, 2), (3, 3), (3, 4)])
        for _ in range(4):
            s.invoke(u, "on_cast", w)
        self.assertEqual(damage(s, w), [200] * 4)
        s.invoke(u, "on_cast", v)
        s.die(v, u)
        self.assertEqual(damage(s, w)[-1], 450)
        self.assertEqual(damage(s, x), [450])
        self.assertEqual(u.champion_state["discs:" + w.uid], [])


class DirectionalFollowupTests(unittest.TestCase):
    def test_annie_cone_uses_shared_burn_and_wound(self):
        s, u, (front, back) = fixture("Annie", [(3, 2), (3, 0)])
        s.invoke(u, "on_cast", front)
        self.assertEqual(front.status["wound"], 4)
        self.assertFalse(back.status)
        advance(s, 4.1)
        self.assertEqual(damage(s, front, "burn"), [0.01 * front.stat("max_hp")] * 4)
        self.assertFalse(damage(s, back))

    def test_illaoi_strikes_only_two_hex_line(self):
        s, u, vs = fixture("Illaoi", [(3, 2), (3, 3), (3, 4), (4, 1)])
        s.invoke(u, "on_cast", vs[0])
        self.assertEqual([damage(s, v) for v in vs], [[120], [120], [], []])
        self.assertEqual(u.champion_state["fame"], 3)

    def test_gwen_splits_row_and_dashes_on_target_death(self):
        s, u, (near, far, off) = fixture("Gwen", [(3, 2), (3, 5), (4, 2)])
        s.invoke(u, "on_cast", near)
        self.assertEqual(damage(s, near), [90, 435])
        self.assertEqual(damage(s, far), [90, 435])
        self.assertFalse(damage(s, off))
        s.die(off, u)
        s.die(near, u)
        self.assertEqual(u.target, far.uid)
        self.assertEqual(u.pos, (3, 4))

    def test_akali_protection_starts_with_cast_then_blinks_beyond(self):
        s, u, (v,) = fixture("Akali_TrueDamage", [(3, 2)])
        u.next_action = 0
        u.mana = u.stat("max_mana")
        s.step()
        self.assertAlmostEqual(u.stat("durability"), 0.3)
        self.assertGreater(u.status["attack_untargetable"], s.t)
        advance(s, 0.15)
        self.assertTrue(any(e.get("reason") == "akali_blink" for e in s.events))
        self.assertNotEqual(v.pos, u.pos)
        advance(s, 1.1)
        self.assertEqual(u.stat("durability"), 0)

    def test_briar_dashes_to_farthest_eligible_target(self):
        s, u, (v, w) = fixture("Briar", [(3, 2), (3, 4)])
        s.invoke(u, "on_cast", v)
        self.assertEqual(u.pos, (3, 3))
        self.assertEqual(u.target, w.uid)
        self.assertEqual(damage(s, w), [95])
        self.assertFalse(damage(s, v))

    def test_window_recasts_refresh_without_stacking(self):
        for name, shots in [("Ashe", 6), ("Briar", 3), ("Graves", 2)]:
            s, u, (v,) = fixture(name, [(3, 2)])
            speed = u.stat("as")
            s.invoke(u, "on_cast", v)
            boosted = u.stat("as")
            s.invoke(u, "on_cast", v)
            self.assertAlmostEqual(u.stat("as"), boosted)
            for _ in range(shots):
                attack(s, u, v)
            self.assertAlmostEqual(u.stat("as"), speed)

    def test_dash_landing_rotates_with_the_board_on_distance_ties(self):
        from env.combat.projectiles import dash_to_target

        teams = [[spec("DA_Locke19", pos=[0, 1])], [spec(pos=[2, 3])]]
        landings = []
        for side in (0, 1):
            sim = Combat(teams if side == 0 else teams[::-1], seed=0, traits=False)
            caster, target = sim.units[side], sim.units[1 - side]
            dash_to_target(sim, caster, target, "locke_teleport")
            landings.append(caster.pos)
        row, col = landings[0]
        self.assertIn((row, col), ((6, 2), (5, 3)))
        self.assertEqual(landings[1], (7 - row, 6 - col))

    def test_locke_marks_line_teleports_and_amplifies_basic_once(self):
        s, u, (near, far, off) = fixture("Locke", [(3, 2), (3, 5), (4, 1)])
        s.invoke(u, "on_cast", near)
        self.assertEqual(u.pos, (3, 4))
        self.assertEqual(u.champion_state["marks"], {near.uid: 3, far.uid: 3})
        self.assertFalse(damage(s, off))
        attack(s, u, far)
        values = [
            e["calculation"]["pre_mitigation"]
            for e in s.events
            if e["kind"] == "damage" and e["target"] == far.uid
        ]
        for actual, expected in zip(
            values, [15, 15 * 1.15, 15 * 1.3, 125 * 1.45, u.base_ad * 1.45, 50 * 1.45]
        ):
            self.assertAlmostEqual(actual, expected)
        self.assertEqual(len(values), 6)

    def test_zeri_fires_six_lasers_from_multiple_locations(self):
        s, u, (v,) = fixture("Zeri", [(3, 4)])
        s.invoke(u, "on_cast", v)
        advance(s, 1)
        self.assertEqual(damage(s, v), [155] * 6)
        self.assertTrue(any(e.get("reason") == "zeri_dash" for e in s.events))
        self.assertEqual(
            {
                e["calculation"]["resistance_ignore"]
                for e in s.events
                if e["kind"] == "damage"
            },
            {0.35},
        )

    def test_pyke_returns_to_original_target(self):
        s, u, (current, low) = fixture("Pyke", [(3, 2), (3, 6)])
        low.hp = 1
        s.invoke(u, "on_tick", 0.05)
        self.assertFalse(low.alive)
        self.assertEqual(
            [e["reason"] for e in s.events if e["kind"] == "move"],
            ["pyke_execute", "pyke_return"],
        )
        self.assertEqual(u.target, current.uid)


class HeartsteelMatchTests(unittest.TestCase):
    def test_bias_selection_reaches_all_seven_members(self):
        from env.combat.trait.da_heartsteel19 import upgraded

        for name in ("KSante", "Kayn", "Alune", "Aphelios", "Ezreal", "Yone", "Sett"):
            with self.subTest(name=name):
                match = Match(3)
                player = match.players[0]
                player.slots = [None] * 37
                teammates = [n for n in ("Alune", "Aphelios", "Sett") if n != name][:2]
                for i, member in enumerate([name, *teammates]):
                    player.slots[i] = Piece(str(i), "DA_" + member + "19")
                player.progress["bias_uids"] = ["0"]
                board = match.combat_board(player)
                sim = Combat([board, [spec()]], seed=1)
                self.assertEqual(
                    [upgraded(sim, a) for a in sim.living(0)], [True, False, False]
                )
                u = sim.units[0]
                v = sim.units[-1]
                v.hp = v.stats["max_hp"] = 1e6
                if name == "Aphelios":
                    self.assertEqual(u.champion_state["chakrams"], 5)
                elif name == "KSante":
                    board[0]["state"].pop("heartsteel_upgrade")
                    control = Combat([board, [spec()]], seed=1).units[0]
                    self.assertAlmostEqual(u.stat("armor") - control.stat("armor"), 25)
                elif name == "Kayn":
                    u.hp = 0.6 * u.stat("max_hp")
                    sim.invoke(u, "on_tick", 0.05)
                    self.assertTrue(u.champion_state["shadow_assassin"])
                elif name == "Alune":
                    sim.invoke(u, "on_cast", v)
                    self.assertEqual(len(damage(sim, v)), 7)
                elif name == "Ezreal":
                    sim.invoke(u, "on_cast", v)
                    raw = 200 * u.stat("ad") / u.base_ad + 0.3 * u.stat("ap")
                    self.assertAlmostEqual(damage(sim, v)[0], 1.25 * raw)
                elif name == "Sett":
                    u.hp *= 0.5
                    before = u.hp
                    sim.invoke(u, "on_tick", 4.0)
                    self.assertGreater(u.hp, before)
                elif name == "Yone":
                    sim.invoke(u, "on_cast", v)
                    hits = [e for e in sim.events if e["kind"] == "damage"]
                    self.assertEqual(hits[0]["calculation"]["resistance_ignore"], 0.3)
