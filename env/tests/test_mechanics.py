"""Set 19 trigger, displacement, multi-target and combat-to-match regressions."""

import unittest
from unittest.mock import patch

from env.combat.engine import Combat
from env.game.combat import captivate_time
from env.game.engine import Match
from env.game.state import Piece
from env.lib.hex import to_local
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
    def test_vladimir_captivates_for_the_exact_debuff_interval(self):
        for dt in (.05, .24):
            with self.subTest(dt=dt):
                s, vlad, (enemy,) = fixture(["Vladimir", "Jhin"], [(4, 2)], traits=True, dt=dt)
                ally = s.units[1]
                before = s.damage(enemy, ally, 100, "true")
                s.cc(enemy, "wound", .71, source=ally)
                self.assertAlmostEqual(s.damage(enemy, ally, 100, "true"), .9 * before)
                s.later(dt, lambda: s.damage(enemy, ally, 100, "true"))
                s.step()
                hit = next(e for e in reversed(s.events) if e["kind"] == "damage")
                self.assertAlmostEqual(hit["amount"], .9 * before)
                s.cc(enemy, "shred", 1.03, source=vlad)
                advance(s, 1.5)
                self.assertAlmostEqual(s.captivate_seconds[0], dt + 1.03)
                self.assertAlmostEqual(s.damage(enemy, ally, 100, "true"), before)

    def test_vladimir_passive_stops_on_death_but_preserves_direct_captivation(self):
        s, vlad, (first, second) = fixture(["Vladimir", "Jhin"], [(4, 2), (4, 3)], traits=True)
        for victim in (first, second):
            s.cc(victim, "sunder", 5, source=vlad)
        s.cc(second, "captivated", 2, source=vlad)
        advance(s, .5)
        s.die(vlad, first)
        ally = s.units[1]
        self.assertAlmostEqual(s.damage(first, ally, 100, "true"), 100)
        self.assertAlmostEqual(s.damage(second, ally, 100, "true"), 90)
        advance(s, 3)
        self.assertEqual(s.captivate_seconds, [2.5, 0])

    def test_thresh_skips_vladimirs_debuffed_target_at_the_same_timestamp(self):
        s, thresh, (near, far) = fixture(["Thresh", "Vladimir"], [(4, 1), (7, 5)], traits=True)
        s.cc(far, "slow", 2, source=thresh, magnitude=.2)
        s.invoke(thresh, "on_tick", 6)
        s.capture()
        statuses = {u["id"]: u["status"] for u in s.snapshots[-1]["units"]}
        self.assertEqual(statuses[far.uid]["captivated"], 2)
        self.assertEqual(statuses[near.uid]["captivated"], 12)
        self.assertEqual([e["target"] for e in s.events if e.get("status") == "captivated"], [near.uid])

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
    def test_yunara_gains_one_orb_per_cast_and_keeps_them_on_retarget(self):
        sim, yunara, (first, second) = fixture(["Yunara", "Yunara"], [(3, 2), (3, 3)])
        copy = sim.units[1]
        first.stats["armor"] = second.stats["armor"] = 25
        for casts in range(4):
            target = first if casts < 2 else second
            if casts:
                sim.invoke(yunara, "on_cast", target)
            sim.events.clear()
            attack(sim, yunara, target)
            self.assertEqual(damage(sim, target, "attack"), [50])
            self.assertEqual(damage(sim, target, "passive"), [17] * casts)
            orbs = [e["amount"] for e in sim.events if e.get("label") == "passive"]
            self.assertAlmostEqual(sum(orbs), 13.6 * casts)
        sim.events.clear()
        attack(sim, copy, second)
        self.assertFalse(damage(sim, second, "passive"))

    def test_yunara_stops_firing_orbs_on_a_lethal_hit(self):
        sim, yunara, (first, other) = fixture("Yunara", [(3, 2), (3, 3)])
        for _ in range(3):
            sim.invoke(yunara, "on_cast", first)
        first.hp = 51
        attack(sim, yunara, first)
        self.assertFalse(first.alive)
        self.assertEqual(damage(sim, first, "passive"), [17])
        self.assertFalse(damage(sim, other))

    def test_zoe_ricochet_spends_only_the_remaining_spell_damage(self):
        for amp, first_mr, shield, second_mr, expected in [
            (.5, 0, 0, 0, 605), (0, 100, 0, 100, 135),
            (0, 100, 50, 0, 170), (0, 0, 50, 100, 160),
        ]:
            with self.subTest(amp=amp, first=first_mr, shield=shield, second=second_mr):
                sim, zoe, (blocker, rear) = fixture("Zoe", [(3, 2), (3, 6)])
                zoe.stats["amp"] = amp
                blocker.hp = 100
                blocker.stats["mr"], rear.stats["mr"] = first_mr, second_mr
                if shield:
                    sim.shield(blocker, shield)
                before = rear.hp
                sim.invoke(zoe, "on_cast", rear)
                self.assertFalse(blocker.alive)
                self.assertAlmostEqual(before - rear.hp, expected)

    def test_zoe_ricochet_does_not_roll_another_critical_hit(self):
        for remainder in (0, 100):
            with self.subTest(excess=remainder):
                gear = ["DA_StrikersFlail", "DA_JeweledGauntlet"]
                sim = Combat([[spec("DA_Zoe19", items=gear)],
                              [spec("DA_Ashe19"), spec("DA_Garen19", 3, pos=[3, 3])]], traits=False)
                zoe, blocker, rear = sim.units
                zoe.stats.update(ap=100, amp=0, crit=1, crit_mult=1.4)
                blocker.hp = 470 * 1.4 - remainder
                blocker.stats["mr"] = 0
                sim.invoke(zoe, "on_cast", rear)
                self.assertEqual(damage(sim, rear), [100] if remainder else [])
                self.assertAlmostEqual(zoe.stat("amp"), .05)

    def test_pinball_rechecks_targetability_between_bounces(self):
        for item in ("DA_EdgeOfNight", "DA_Artifact_ZhonyasParadox"):
            with self.subTest(item=item):
                sim = Combat([[spec("DA_MissFortune19")],
                              [spec("DA_Taric19", items=[item]), spec("DA_Sett19", 3, pos=[1, 4])]],
                             traits=False, max_time=1)
                caster, first, second = sim.units
                for unit in sim.units:
                    unit.next_action = 10
                first.hp *= .41
                sim.invoke(caster, "on_cast", first)
                self.assertGreater(first.status["untargetable"], sim.t)
                hits = [e["target"] for e in sim.run()["events"] if e.get("label") == "ability"]
                self.assertEqual(hits, [first.uid] + [second.uid] * 11)

    def test_pinball_resumes_bounces_when_target_becomes_available(self):
        sim = Combat([[spec("DA_MissFortune19")],
                      [spec("DA_Taric19", 3), spec("DA_Sett19", 3, pos=[1, 4])]],
                     traits=False, max_time=1)
        caster, first, second = sim.units
        for unit in sim.units:
            unit.next_action = 10
        sim.cc(first, "untargetable", .3)
        sim.invoke(caster, "on_cast", first)
        hits = [e for e in sim.run()["events"] if e.get("label") == "ability"]
        self.assertEqual(len(hits), 12)
        self.assertTrue(all(e["target"] == second.uid for e in hits if e["t"] < .3))
        self.assertTrue(any(e["target"] == first.uid for e in hits if e["t"] >= .3))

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
        for victim, factor in ((v, 1), (w, 0.4), (x, 0.4)):
            self.assertAlmostEqual(damage(s, victim, "attack")[0], u.base_ad * factor)
            self.assertEqual(damage(s, victim, "passive"), [25 * factor] * 3)
        self.assertFalse(damage(s, y))
        for _ in range(3):
            attack(s, u, v)
        self.assertEqual(u.champion_state["violins"], 3)

    def test_jhin_ascension_by_star(self):
        for star, speed, shots in ((1, .84, 12), (2, .84, 12), (3, 1.04, 4)):
            with self.subTest(star=star):
                s = Combat([[spec("DA_Jhin19", star)], [spec("DA_Garen19", 3)]], traits=False)
                u, target = s.units
                self.assertAlmostEqual(s.attack_speed(u), speed)
                s.buff(u, "as", .25 * speed)
                self.assertAlmostEqual(s.attack_speed(u), speed)
                self.assertAlmostEqual(u.stat("ad"), 1.2 * u.base_ad)
                for _ in range(shots):
                    self.assertEqual(u.stat("range"), 5)
                    attack(s, u, target)
                self.assertGreaterEqual(u.stat("range"), 10)
                self.assertEqual(u.champion_state["violins"], 0)
                for _ in range(4):
                    attack(s, u, target)
                self.assertEqual(u.champion_state["violins"], 3)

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
    def test_painted_ground_follows_position_between_actions(self):
        s, akali, (marked, other) = fixture(["AkaliKDA", "Vladimir", "Jhin"],
                                            [(4, 1), (4, 4)], traits=True)
        s.invoke(akali, "on_cast", marked)
        jhin = s.units[2]
        normal = s.damage(jhin, other, 100, "true")
        marked.pos, other.pos = other.pos, marked.pos
        self.assertAlmostEqual(s.damage(jhin, other, 100, "true"), normal * 1.1)
        self.assertAlmostEqual(s.damage(other, jhin, 100, "true"), 90)
        s.step()
        marked.pos, other.pos = other.pos, marked.pos
        self.assertAlmostEqual(s.damage(jhin, other, 100, "true"), normal)
        self.assertAlmostEqual(s.damage(other, jhin, 100, "true"), 100)
        self.assertNotIn("vulnerable", s.unit_snapshot(other)["status"])
        s.step()
        self.assertAlmostEqual(s.captivate_seconds[0], 3 * s.dt)

    def test_akali_paint_amplifies_damage_on_marked_enemies_and_painted_ground(self):
        s, akali, (marked, other) = fixture("AkaliKDA", [(4, 1), (4, 4)])
        s.invoke(akali, "on_cast", marked)
        self.assertAlmostEqual(s.damage(akali, marked, 100, "true"), 110)
        self.assertAlmostEqual(s.damage(akali, other, 100, "true"), 100)
        marked.pos, other.pos = other.pos, marked.pos
        s.step()
        for victim in (marked, other):
            self.assertAlmostEqual(s.damage(akali, victim, 100, "true"), 110)

    def test_akali_paints_both_targets_on_a_hex_boundary(self):
        for side in (0, 1):
            boards = [[spec("DA_AkaliKDA19")], [spec("DA_Ashe19", pos=[0, c]) for c in (5, 4)]]
            sim = Combat(boards[::-1] if side else boards, traits=False, max_time=.5)
            caster, = sim.living(side)
            caster.mana = caster.stat("max_mana")
            sim.run()
            self.assertEqual([len(damage(sim, v)) for v in sim.enemies(caster)], [1, 1])
            cells = caster.champion_state["painted_hexes"]
            self.assertEqual([to_local(side, p) for p in cells], [(0, 3), (-1, 2), (-1, 1)])

    def test_cast_landings_break_ties_in_caster_frame(self):
        for name, expected in (
            ("Zeri", [(0, 4), (-1, 4)]),
            ("Akali_TrueDamage", [(-1, 4)]),
            ("Lucian", [(3, 1)]),
            ("Aurora", [(3, 0), (0, 3)]),
        ):
            for side in (0, 1):
                with self.subTest(champion=name, side=side):
                    boards = [[spec(f"DA_{name}19")], [spec("DA_Garen19", 3)]]
                    sim = Combat(boards[::-1] if side else boards, traits=False)
                    caster = sim.living(side)[0]
                    caster.mana = caster.stat("max_mana")
                    advance(sim, 1.1)
                    moves = [to_local(side, e["position"]) for e in sim.events
                             if e["kind"] == "move" and e["source"] == caster.uid]
                    self.assertEqual(moves, expected)

    def test_zeri_mirrored_dashes_keep_same_laser_targets(self):
        for side in (0, 1):
            with self.subTest(side=side):
                enemies = [spec("DA_Garen19", 3, pos=[0, col]) for col in (3, 0)]
                boards = [[spec("DA_Zeri19")], enemies]
                sim = Combat(boards[::-1] if side else boards, traits=False)
                caster = sim.living(side)[0]
                center, outer = sim.enemies(caster)
                caster.mana = caster.stat("max_mana")
                caster.target = center.uid
                advance(sim, 0.5)
                self.assertEqual(damage(sim, center), [155] * 6)
                self.assertEqual(damage(sim, outer), [])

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

    def test_gwen_cone_uses_attack_origin_even_when_the_first_hit_kills(self):
        for hp in (1, 20):
            with self.subTest(hp=hp):
                s, u, (near, behind) = fixture("Gwen", [(4, 3), (5, 2)])
                u.pos = (3, 3)
                near.hp = hp
                attack(s, u, near)
                self.assertFalse(near.alive)
                self.assertEqual(u.target, behind.uid)
                self.assertNotEqual(u.pos, (3, 3))
                self.assertEqual(damage(s, behind, "passive"), [22])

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

    def test_pyke_cannot_acquire_or_execute_a_hidden_enemy(self):
        s, u, (current, low) = fixture("Pyke", [(3, 2), (3, 6)])
        low.hp = 1
        s.cc(low, "untargetable", 1)
        casts = u.casts
        s.invoke(u, "on_tick", .05)
        self.assertEqual(u.casts, casts)
        s.invoke(u, "on_cast", current)
        self.assertTrue(low.alive)
        s.t = 1
        s.invoke(u, "on_tick", .05)
        self.assertFalse(low.alive)

    def test_execute_respects_invulnerability_until_expiry(self):
        s, u, (target,) = fixture("Pyke", [(3, 2)])
        target.hp = 1
        s.cc(target, "invulnerable", 1)
        self.assertEqual(s.execute(u, target), 0)
        self.assertEqual(target.hp, 1)
        s.t = 1
        self.assertEqual(s.execute(u, target), 1)
        self.assertFalse(target.alive)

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


class ThreshDrainTests(unittest.TestCase):
    def test_summon_starts_with_its_own_undrained_health_pool(self):
        sim = self.cast()
        _, owner = sim.units
        advance(sim, .25)
        self.assertLess(owner.stat("max_hp"), owner.base_hp)
        sim.summon(owner, "orchestra", hp=500)
        summon = sim.units[-1]
        self.assertEqual(summon.hp, 500)
        self.assertEqual(summon.stat("max_hp"), 500)

    def cast(self, star=1, targets=1):
        enemies = [spec("DA_Garen19", 3, pos=[0, 3 + i]) for i in range(targets)]
        sim = Combat([[spec("DA_Thresh19", star)], enemies], traits=False)
        for unit in sim.units:
            unit.next_action = 10
        sim.invoke(sim.units[0], "on_cast", sim.units[1])
        return sim

    def test_pulse_times_and_total_by_star(self):
        for star, total in enumerate((50, 75, 1000), 1):
            with self.subTest(star=star):
                sim = self.cast(star)
                caster, target = sim.units
                advance(sim, 3.25)
                pulses = [e for e in sim.events if e["kind"] == "buff"
                          and e["stat"] == "max_hp" and e["value"] > 0]
                self.assertEqual([e["t"] for e in pulses], [i / 4 for i in range(1, 13)])
                for pulse in pulses:
                    self.assertAlmostEqual(pulse["value"], total / 12)
                self.assertAlmostEqual(caster.stat("max_hp"), caster.base_hp + total)
                self.assertAlmostEqual(target.stat("max_hp"), target.base_hp - total)

    def test_dead_target_stops_contributing_and_caster_death_ends_drain(self):
        sim = self.cast(star=2, targets=2)
        caster, first, second = sim.units
        advance(sim, 0.25)
        sim.damage(caster, first, 1e6, "true")
        advance(sim, 0.5)
        sim.damage(second, caster, 1e6, "true")
        advance(sim, 3.25)
        self.assertAlmostEqual(first.stat("max_hp"), first.base_hp - 6.25)
        self.assertAlmostEqual(second.stat("max_hp"), second.base_hp - 12.5)
        self.assertAlmostEqual(caster.stat("max_hp"), caster.base_hp + 18.75)

    def test_drain_is_flat_after_health_modifiers(self):
        allies = [spec(), spec("DA_Elise19", pos=[1, 3])]
        sim = Combat([[spec("DA_Thresh19", 3)], allies])
        caster, sett, elise = sim.units
        caster.stats["ap"] = 150
        for unit in sim.units:
            unit.next_action = 10
        starting = sett.stat("max_hp")
        other = elise.stat("max_hp")
        self.assertGreater(starting, sett.base_hp)
        sim.invoke(caster, "on_cast", sett)
        advance(sim, .25)
        self.assertAlmostEqual(sett.stat("max_hp"), starting - 1500 / 12)
        advance(sim, 3)
        self.assertAlmostEqual(sett.stat("max_hp"), 1)
        self.assertAlmostEqual(sett.hp, 1)
        self.assertAlmostEqual(caster.stat("max_hp") - caster.base_hp,
                               starting - 1 + min(1500, other - 1))

    def test_temporary_health_expiring_after_drain_cannot_kill(self):
        sim = Combat([[spec("DA_Thresh19", 3)], [spec()]], traits=False)
        caster, target = sim.units
        caster.next_action = target.next_action = 10
        sim.buff(target, "max_hp", 175, 5)
        sim.invoke(caster, "on_cast", target)
        advance(sim, 5)
        self.assertTrue(target.alive)
        self.assertEqual(target.stat("max_hp"), 1)
        self.assertEqual(target.hp, 1)


class RenataPulses(unittest.TestCase):
    def fight(self, star=1):
        enemies = [spec('DA_Alistar19', 3, pos=[0, col]) for col in (3, 2, 4, 1)]
        sim = Combat([[spec('DA_RenataGlasc19', star)], enemies], traits=False)
        for unit in sim.units:
            unit.next_action = 100
        return sim, sim.units[0], sim.nearest(sim.units[0])

    def test_primary_and_secondary_toxin_damage(self):
        for star, base in enumerate((175, 260, 600), 1):
            with self.subTest(star=star):
                sim, caster, enemies = self.fight(star)
                sim.buff(caster, 'ap', 30)
                sim.invoke(caster, 'on_cast', enemies[0])
                advance(sim, 16)
                for enemy, stacks in zip(enemies, (2, 1, 1, 0)):
                    hits = [e for e in sim.events if e['kind'] == 'damage'
                            and e['target'] == enemy.uid]
                    self.assertEqual([e['t'] for e in hits],
                                     [i / 4 for i in range(1, 61)] if stacks else [])
                    for hit in hits:
                        self.assertEqual((hit['label'], hit['damage_type']), ('dot', 'magic'))
                        self.assertAlmostEqual(hit['calculation']['raw'], base * 1.3 * stacks / 60)

    def test_expired_stacks_no_longer_affect_target_priority(self):
        sim, caster, (primary, near, middle, far) = self.fight()
        sim.invoke(caster, 'on_cast', far)
        advance(sim, 5)
        sim.invoke(caster, 'on_cast', primary)
        # Middle was unpoisoned and takes priority on cast two. Far's
        # first application expires while near and middle are still poisoned.
        self.assertEqual(middle.status['captivated'], 8)
        self.assertEqual(far.status['captivated'], 3)
        advance(sim, 16)
        sim.invoke(caster, 'on_cast', primary)
        self.assertEqual(far.status['captivated'], 19)
        self.assertEqual(near.status['captivated'], 19)
        self.assertEqual(middle.status['captivated'], 8)
        advance(sim, 16.25)
        hits = [e for e in sim.events if e['kind'] == 'damage' and e['t'] == 16.25]
        self.assertCountEqual([e['target'] for e in hits],
                              [primary.uid, primary.uid, near.uid, near.uid, middle.uid, far.uid])


class TeemoViralTests(unittest.TestCase):
    def test_zombie_walk_rounds_only_the_final_arrival(self):
        for dt in (.05, .08, .24, .25):
            with self.subTest(dt=dt):
                enemies = [spec("DA_Taric19", pos=[0, col]) for col in (0, 5)]
                sim = Combat([[spec("DA_Teemo19")], enemies], traits=False, dt=dt)
                teemo, victim, fresh = sim.units
                for unit in sim.units:
                    unit.next_action = 10
                sim.invoke(teemo, "on_attack", victim)
                sim.die(victim, teemo)
                advance(sim, 3)
                blast, = [e for e in sim.events if e.get("label") == "ability"]
                self.assertEqual(blast["target"], fresh.uid)
                # Seek starts next tick, then four walking steps to adjacency.
                self.assertGreaterEqual(blast["t"], dt + 1)
                self.assertLess(blast["t"], 2 * dt + 1)

    def test_infection_survives_teemo_and_explodes_once_on_death(self):
        sim = Combat([[spec("DA_Teemo19"), spec("DA_Ashe19", pos=[3, 5])],
                      [spec("DA_Taric19"), spec("DA_Taric19", pos=[0, 4])]], traits=False)
        teemo, ally, infected, neighbor = sim.units
        for unit in sim.units:
            unit.next_action = 10
        sim.invoke(teemo, "on_attack", infected)
        sim.die(teemo, infected)
        infected.hp = 1
        advance(sim, .7)
        self.assertFalse(infected.alive)
        self.assertTrue(ally.alive)
        self.assertIn("viral:" + neighbor.uid, teemo.champion_state)
        self.assertNotIn("viral:" + infected.uid, teemo.champion_state)
        blasts = [e for e in sim.events if e.get("label") == "ability" and e["target"] == neighbor.uid]
        self.assertEqual(len(blasts), 1)
        self.assertEqual(blasts[0]["source"], teemo.uid)

    def test_zombie_seeks_uninfected_enemy_before_exploding(self):
        for side in (0, 1):
            with self.subTest(side=side):
                boards = [[spec("DA_Teemo19")],
                          [spec("DA_Taric19", pos=[0, col]) for col in (0, 1, 5, 6)]]
                sim = Combat(boards if not side else boards[::-1], traits=False)
                teemo = sim.living(side)[0]
                victim, infected, fresh, far = sim.living(1 - side)
                for unit in sim.units:
                    unit.next_action = 10
                for unit in (victim, infected):
                    sim.invoke(teemo, "on_attack", unit)
                sim.die(victim, teemo)
                advance(sim, 3)
                blasts = [e["target"] for e in sim.events if e.get("label") == "ability"]
                self.assertEqual(blasts, [fresh.uid])
                self.assertIn("viral:" + fresh.uid, teemo.champion_state)
                self.assertNotIn("viral:" + far.uid, teemo.champion_state)
                self.assertTrue(self.dots(sim, fresh))

    def infect(self, star=1):
        enemies = [spec("DA_Garen19", 3, pos=[0, col]) for col in (3, 4)]
        sim = Combat([[spec("DA_Teemo19", star)], enemies], traits=False)
        for unit in sim.units:
            unit.next_action = 30
        teemo, target, neighbor = sim.units
        sim.invoke(teemo, "on_attack", target)
        return sim, teemo, target, neighbor

    def dots(self, sim, target):
        return [e for e in sim.events if e.get("label") == "dot" and e["target"] == target.uid]

    def test_half_second_ticks_keep_full_damage_at_each_star(self):
        for star, total in enumerate((85, 130, 1337), 1):
            with self.subTest(star=star):
                sim, teemo, target, _ = self.infect(star)
                advance(sim, 15.5)
                dots = self.dots(sim, target)
                self.assertEqual([e["t"] for e in dots], [i / 2 for i in range(1, 31)])
                self.assertAlmostEqual(sum(e["calculation"]["raw"] for e in dots), total)
                self.assertNotIn("viral:" + target.uid, teemo.champion_state)

    def test_overlapping_damage_and_last_infection_expiry(self):
        for death, explodes in ((15.5, True), (16.05, False)):
            with self.subTest(death=death):
                sim, teemo, target, neighbor = self.infect()
                advance(sim, 1)
                sim.invoke(teemo, "on_attack", target)
                advance(sim, death)
                sim.die(target, teemo)
                advance(sim, death + 0.1)
                self.assertEqual(neighbor.hp < neighbor.base_hp, explodes)
                self.assertEqual("viral:" + neighbor.uid in teemo.champion_state, explodes)
                self.assertEqual(len(self.dots(sim, target)), 59 if explodes else 60)

    def test_last_tick_can_trigger_explosion_but_later_death_cannot(self):
        for lethal_tick in (True, False):
            with self.subTest(lethal_tick=lethal_tick):
                sim, teemo, target, neighbor = self.infect()
                advance(sim, 14.95)
                if lethal_tick:
                    target.hp = 1
                advance(sim, 15.05)
                if not lethal_tick:
                    sim.die(target, teemo)
                advance(sim, 15.2)
                self.assertFalse(target.alive)
                blasts = [e for e in sim.events if e["kind"] == "damage" and e["target"] == neighbor.uid]
                self.assertEqual(len(blasts), int(lethal_tick))

    def test_simultaneous_infections_second_final_hit_explodes_once(self):
        sim, teemo, target, neighbor = self.infect()
        sim.invoke(teemo, "on_attack", target)
        advance(sim, 14.95)
        target.hp = 2
        advance(sim, 15.2)
        self.assertFalse(target.alive)
        self.assertEqual(len(self.dots(sim, target)), 60)
        blasts = [e for e in sim.events if e["kind"] == "damage" and e["target"] == neighbor.uid]
        self.assertEqual(len(blasts), 1)


class FieldAndBeamTests(unittest.TestCase):
    def test_nasus_field_tracks_range_and_heals_at_half_second_intervals(self):
        sim, u, (victim, far) = fixture(["Nasus", "Ashe"], [(3, 2), (7, 6)])
        ally = sim.units[1]
        ally.pos = (3, 0)
        u.hp = ally.hp = 1
        victim.stats["max_hp"] = victim.hp = 600
        sim.invoke(u, "on_cast", victim)
        advance(sim, .5)
        self.assertAlmostEqual(u.hp, 51)
        self.assertAlmostEqual(ally.hp, 11)
        self.assertEqual(damage(sim, victim), [15])
        self.assertAlmostEqual(victim.status["captivated"], 1.05)
        self.assertFalse(damage(sim, far))
        ally.pos = (6, 0)
        advance(sim, 5.25)
        self.assertAlmostEqual(u.hp, 501)
        self.assertAlmostEqual(ally.hp, 11)
        self.assertEqual(damage(sim, victim), [15] * 10)
        self.assertAlmostEqual(victim.status["captivated"], 5.55)

    def test_malzahar_beam_and_explosions_have_distinct_cadences(self):
        sim, u, (primary, neighbor, far) = fixture("Malzahar", [(3, 2), (3, 3), (3, 5)])
        sim.invoke(u, "on_cast", primary)
        advance(sim, .25)
        self.assertEqual(damage(sim, primary), [275 / 8])
        self.assertNotIn("shred", primary.status)
        advance(sim, 2.25)
        self.assertEqual(damage(sim, primary), [275 / 8, 275 / 8, 36] * 4)
        self.assertEqual(damage(sim, neighbor), [36] * 4)
        self.assertEqual(damage(sim, far), [])
        self.assertEqual(neighbor.status["shred"], 6)
        self.assertEqual(primary.status["shred"], 6)


class DiscRewindTests(unittest.TestCase):
    def test_transferred_disc_keeps_its_timer(self):
        sim, yuumi, (first, second) = fixture('Yuumi', [(3, 2), (3, 3)])
        advance(sim, .3)
        sim.invoke(yuumi, 'on_cast', first)
        advance(sim, .8)
        sim.die(first, yuumi)
        advance(sim, 1.25)
        self.assertEqual(second.stat('mr'), 0)
        advance(sim, 1.3)
        self.assertEqual(second.stat('mr'), -1)
        self.assertEqual(damage(sim, second), [])

    def test_shred_tracks_each_disc_from_impact_and_stops_on_topple(self):
        sim, yuumi, (target,) = fixture('Yuumi', [(3, 2)])
        advance(sim, .8)
        sim.invoke(yuumi, 'on_cast', target)
        advance(sim, 1.1)
        self.assertEqual(target.stat('mr'), 0)
        sim.invoke(yuumi, 'on_cast', target)
        advance(sim, 1.8)
        self.assertEqual(target.stat('mr'), -1)
        advance(sim, 2.1)
        self.assertEqual(target.stat('mr'), -2)
        for _ in range(3):
            sim.invoke(yuumi, 'on_cast', target)
        advance(sim, 4)
        self.assertEqual(target.stat('mr'), -2)
        self.assertEqual(damage(sim, target)[-1], 450)
        self.assertEqual(len(damage(sim, target)), 6)

    def test_rewind_starts_after_a_quarter_second_and_finishes_at_four(self):
        for dt in (.01, .05, .25):
            with self.subTest(dt=dt):
                sim, ekko, (enemy,) = fixture('Ekko', [(3, 2)], dt=dt)
                advance(sim, .5)
                hp = ekko.hp
                sim.damage(enemy, ekko, 320, 'true')
                advance(sim, 4.5 - dt)
                self.assertEqual(ekko.hp, hp - 320 + 15 * 7)
                advance(sim, 5)
                heals = [(e['t'], e['amount']) for e in sim.events if e['kind'] == 'heal']
                self.assertEqual(heals, [(.5 + i / 4, 7) for i in range(1, 17)])

    def test_cast_consumes_only_unpaid_rewind_from_overlapping_hits(self):
        sim, ekko, (enemy,) = fixture('Ekko', [(3, 2)])
        hp = ekko.hp
        sim.shield(ekko, 50)
        sim.damage(enemy, ekko, 370, 'true')
        advance(sim, .1)
        sim.damage(enemy, ekko, 160, 'true')
        advance(sim, .3)
        self.assertEqual(ekko.hp, hp - 480 + 7)
        sim.invoke(ekko, 'on_cast', enemy)
        self.assertEqual(ekko.hp, hp - 480 + 168 + 125)
        self.assertEqual(damage(sim, enemy), [230])
        advance(sim, 5)
        self.assertEqual(ekko.hp, hp - 480 + 168 + 125)
