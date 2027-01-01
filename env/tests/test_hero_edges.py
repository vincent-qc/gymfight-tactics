"""Isolated hero behavior at targeting, timing and resource boundaries."""
import unittest

from env.combat import augments
from env.combat.engine import Combat
from env.tests.test_combat import spec
from training.loadouts import HEROES


class HeroEdgeTests(unittest.TestCase):
    def board(self, name, *positions, allies=(), star=1, items=()):
        cid = f"DA_{name}19"
        enemies = [spec("DA_Ashe19", 3, pos=[0, i]) for i in range(len(positions))]
        self.sim = Combat([[spec(cid, star, list(items)), *allies], enemies], traits=False,
                          augments=[[HEROES[cid]], []], dt=.01)
        self.hero = self.sim.units[0]
        if "bear" not in self.hero.kernel_state["augment_hero"]:
            self.hero.pos = (4, 3)
        for unit in self.sim.units:
            unit.next_action = 1000
            unit.stats["crit"] = 0
        targets = self.sim.units[1 + len(allies):]
        for unit, pos in zip(targets, positions):
            unit.pos = pos
        return targets

    def cast(self, target):
        self.sim.invoke(self.hero, "on_cast", target)

    def advance_to(self, seconds):
        while self.sim.t < seconds:
            self.sim.step()

    def hits(self):
        return [(e["target"], e["calculation"]["raw"]) for e in self.sim.events
                if e["source"] == self.hero.uid and e["kind"] == "damage"
                and e["label"] in ("ability", "attack")]

    def test_annie_without_tibbers_stays_vulnerable_and_gains_no_ap(self):
        enemy, = self.board("Annie", (4, 4))
        hp, ap = self.hero.hp, self.hero.stat("ap")
        self.sim.damage(enemy, self.hero, 50, "true", proc=False)
        self.advance_to(2)
        self.assertEqual(self.hero.hp, hp - 50)
        self.assertEqual(self.hero.stat("ap"), ap)

    def test_annie_skips_hidden_secondary_targets_until_they_return(self):
        primary, hidden, near, edge = self.board("Annie", (4, 2), (4, 1), (4, 3), (4, 4))
        self.sim.cc(hidden, "untargetable", 1)
        self.cast(primary)
        self.assertEqual(self.hits(), [(primary.uid, 190), (near.uid, 60), (edge.uid, 60)])
        self.advance_to(1)
        self.cast(primary)
        self.assertEqual(self.hits()[3:], [(primary.uid, 190), (hidden.uid, 60), (near.uid, 60)])

    def test_annie_secondary_range_is_measured_from_primary(self):
        primary, edge, outside = self.board("Annie", (4, 0), (4, 2), (4, 4), star=3)
        self.cast(primary)
        self.assertEqual(self.hits(), [(primary.uid, 475), (edge.uid, 145)])
        self.assertEqual(outside.hp, outside.stat("max_hp"))

    def test_annie_follows_highest_star_tibbers_when_bears_split(self):
        bears = [spec("DA_Tibbers19", 2, pos=[1, 0]), spec("DA_Tibbers19", pos=[1, 1])]
        self.board("Annie", (4, 4), allies=bears)
        strong, weak = self.sim.units[1:3]
        self.assertEqual(self.hero.pos, strong.pos)
        strong.pos, weak.pos = (3, 3), (3, 1)
        self.sim.step()
        self.assertEqual(self.hero.pos, strong.pos)

    def test_annie_tracks_bear_movement_and_death_without_waiting_for_her_turn(self):
        for side in (0, 1):
            for seed in (0, 1, 2, 3):
                with self.subTest(side=side, seed=seed):
                    team = [spec("DA_Annie19", pos=[3, 1]), spec("DA_Tibbers19", pos=[2, 3])]
                    boards = [team, [spec("DA_Jhin19", 3, pos=[3, 3])]]
                    picks = [[HEROES["DA_Annie19"]], []]
                    sim = Combat(boards if side == 0 else boards[::-1], seed=seed,
                                 augments=picks if side == 0 else picks[::-1])
                    annie, bear = sim.living(side)
                    start = bear.pos
                    while bear.alive and sim.t < 10:
                        sim.step()
                        if bear.alive:
                            self.assertEqual(annie.pos, bear.pos)
                    self.assertNotEqual(bear.pos, start)
                    self.assertFalse(bear.alive)
                    self.assertNotEqual(annie.pos, bear.pos)
                    self.assertNotIn("invulnerable", annie.status)
                    self.assertNotIn("untargetable", annie.status)
                    moves = [e for e in sim.events if e.get("reason") == "hero_dismount"]
                    self.assertEqual([e["t"] for e in moves], [sim.t])

    def test_annie_stops_riding_immediately_on_execute(self):
        enemy, = self.board("Annie", (4, 4), allies=[spec("DA_Tibbers19", pos=[1, 0])])
        bear = self.sim.units[1]
        self.sim.execute(enemy, bear)
        self.assertIn(self.hero, self.sim.nearest(enemy))
        self.assertEqual(self.sim.damage(enemy, self.hero, 10, "true"), 10)

    def test_annie_keeps_earned_ap_but_stops_growing_after_dismount(self):
        enemy, = self.board("Annie", (4, 4), allies=[spec("DA_Tibbers19", pos=[1, 0])])
        self.advance_to(1.99)
        self.sim.execute(enemy, self.sim.units[1])
        self.advance_to(3)
        self.cast(enemy)
        self.assertEqual(self.hero.stat("ap"), 104)
        self.assertAlmostEqual(self.hits()[0][1], 190 * 1.04)

    def test_annie_retargets_when_primary_becomes_untargetable(self):
        hidden, near, far = self.board("Annie", (4, 0), (4, 4), (0, 0))
        hidden.status["untargetable"] = 1
        self.cast(hidden)
        self.assertEqual(self.hits(), [(near.uid, 190)])
        self.assertEqual(far.hp, far.stat("max_hp"))

    def test_elise_recast_prefers_lowest_health_including_fourth_hex(self):
        first, near, far = self.board("Elise", (4, 4), (4, 2), (0, 3))
        first.hp, near.hp, far.hp = 1, 500, 400
        self.cast(first)
        self.advance_to(.89)
        self.assertEqual(self.hits(), [(first.uid, 250)])
        self.advance_to(.9)
        self.assertEqual(self.hits()[-1], (far.uid, 175))
        self.assertNotIn("untargetable", self.hero.status)

    def test_elise_recast_releases_mana_lock_on_the_hit_step(self):
        for start, end in ((.50, 1.40), (.55, 1.45), (.60, 1.50)):
            with self.subTest(start=start):
                first, second = self.board("Elise", (4, 4), (4, 2))
                self.advance_to(start)
                first.hp = 1
                self.hero.mana = 0
                self.cast(first)
                self.advance_to(round(end - self.sim.dt, 8))
                self.assertEqual(self.sim.gain_mana(self.hero, 5), 0)
                self.sim.step()
                self.assertEqual(self.hits()[-1], (second.uid, 175))
                self.assertEqual(self.sim.gain_mana(self.hero, 5), 5)

    def test_elise_kill_without_in_range_enemy_does_not_hide(self):
        first, distant = self.board("Elise", (4, 4), (0, 0))
        first.hp = 1
        self.cast(first)
        self.assertFalse(first.alive)
        self.assertNotIn("untargetable", self.hero.status)
        self.advance_to(1)
        self.assertEqual(distant.hp, distant.stat("max_hp"))

    def test_elise_surviving_victim_prevents_recast_even_with_fragile_neighbor(self):
        first, fragile = self.board("Elise", (4, 4), (4, 2))
        fragile.hp = 1
        self.cast(first)
        self.advance_to(1)
        self.assertTrue(first.alive)
        self.assertEqual(self.hits(), [(first.uid, 250)])
        self.assertTrue(fragile.alive)

    def test_elise_does_not_jump_to_a_hidden_recast_target(self):
        first, second = self.board("Elise", (4, 4), (4, 1))
        first.hp = 1
        start = self.hero.pos
        self.cast(first)
        self.assertIn("untargetable", self.hero.status)
        self.sim.cc(second, "untargetable", 2)
        self.advance_to(.9)
        self.assertNotIn("untargetable", self.hero.status)
        self.assertEqual(self.hero.pos, start)
        self.assertEqual(self.hits(), [(first.uid, 250)])

    def test_elise_dead_recast_target_ends_hide_without_moving(self):
        first, second, other = self.board("Elise", (4, 4), (4, 1), (4, 6),
                                         allies=[spec(pos=[1, 0])])
        first.hp = second.hp = 1
        start = self.hero.pos
        self.cast(first)
        self.assertIn("untargetable", self.hero.status)
        self.sim.execute(self.sim.units[1], second)
        self.advance_to(.9)
        self.assertNotIn("untargetable", self.hero.status)
        self.assertEqual(self.hero.pos, start)
        self.assertEqual(other.hp, other.stat("max_hp"))

    def test_elise_chained_bites_keep_same_recast_multiplier(self):
        first, second, third = self.board("Elise", (4, 4), (4, 5), (4, 6), star=2)
        first.hp = second.hp = 1
        self.cast(first)
        self.advance_to(1.8)
        self.assertEqual(self.hits(), [(first.uid, 375), (second.uid, 262.5), (third.uid, 262.5)])

    def test_kennen_lightning_tracks_original_storm_victim_after_movement(self):
        first, outside = self.board("Kennen", (4, 4), (0, 0))
        self.cast(first)
        first.pos, outside.pos = outside.pos, first.pos
        self.advance_to(.19)
        self.assertEqual(self.hits(), [(first.uid, 25)])
        self.advance_to(.2)
        self.assertEqual(self.hits(), [(first.uid, 25), (first.uid, 90)])

    def test_kennen_death_cancels_pending_lightning(self):
        enemy, = self.board("Kennen", (4, 4), allies=[spec(pos=[1, 0])])
        self.cast(enemy)
        self.sim.damage(enemy, self.hero, 10000, "true", proc=False)
        self.assertFalse(self.hero.alive)
        self.advance_to(.3)
        self.assertEqual(self.hits(), [(enemy.uid, 25)])

    def test_kennen_dashes_to_farthest_reachable_enemy_and_hits_path_once(self):
        near, far, outside = self.board("Kennen", (4, 2), (4, 6), (0, 3))
        self.cast(near)
        self.assertEqual(self.hero.pos, (4, 5))
        self.assertCountEqual(self.hits(), [(near.uid, 25), (far.uid, 25)])
        self.assertEqual(outside.hp, outside.stat("max_hp"))

    def test_kennen_storm_kill_adds_true_damage_to_same_cast_lightning(self):
        first, survivor = self.board("Kennen", (4, 2), (4, 4))
        first.hp = 1
        self.cast(first)
        self.assertFalse(first.alive)
        self.advance_to(.2)
        bolts = [(e["target"], e["amount"]) for e in self.sim.events
                 if e["kind"] == "damage" and e["damage_type"] == "true"]
        self.assertEqual(bolts, [(survivor.uid, 2)])

    def test_kennen_rod_scales_both_storm_and_lightning(self):
        enemy, = self.board("Kennen", (4, 4), star=2, items=["DA_Component_NeedlesslyLargeRod"])
        self.cast(enemy)
        self.advance_to(.2)
        storm, lightning = self.hits()
        self.assertAlmostEqual(storm[1], 35 * 1.1)
        self.assertAlmostEqual(lightning[1], 135 * 1.1)

    def test_lillia_prefers_larger_group_when_dust_is_tied(self):
        lone, left, right = self.board("Lillia", (4, 2), (4, 5), (4, 6))
        self.cast(lone)
        self.assertCountEqual(self.hits(), [(left.uid, 20), (right.uid, 20)])

    def test_lillia_prioritizes_fresh_target_over_larger_dusted_group(self):
        lone, left, right = self.board("Lillia", (4, 2), (4, 5), (4, 6))
        for unit in (left, right):
            unit.kernel_state["dream_dust"] = {self.hero.uid: [16]}
        self.cast(left)
        self.assertEqual(self.hits(), [(lone.uid, 20)])

    def test_lillia_expired_dust_no_longer_discourages_larger_group(self):
        lone, left, right = self.board("Lillia", (4, 2), (4, 5), (4, 6))
        for unit in (left, right):
            unit.kernel_state["dream_dust"] = {self.hero.uid: [1]}
        self.advance_to(1)
        self.cast(lone)
        for unit in (left, right):
            self.assertEqual(unit.kernel_state["dream_dust"][self.hero.uid], [17])

    def test_lillia_reconsiders_a_cluster_at_exact_dust_expiry(self):
        from env.combat.heroes import dust

        lone, left, right = self.board("Lillia", (4, 2), (4, 5), (4, 6))
        self.sim.t = 2.24
        for enemy in (left, right):
            dust(self.sim, self.hero, enemy)
        self.advance_to(18.24)
        self.cast(lone)
        self.assertCountEqual(self.hits(), [(left.uid, 20), (right.uid, 20)])

    def test_lillia_no_reachable_spin_leaves_position_and_enemy_unchanged(self):
        enemy, = self.board("Lillia", (0, 0))
        start = self.hero.pos
        self.cast(enemy)
        self.assertEqual(self.hero.pos, start)
        self.assertNotIn("dream_dust", enemy.kernel_state)
        self.assertFalse(self.hits())

    def test_lillia_dust_delivers_sixteen_ticks_then_stops(self):
        enemy, = self.board("Lillia", (4, 4), star=2)
        self.cast(enemy)
        self.advance_to(17)
        ticks = [e for e in self.sim.events if e["kind"] == "damage" and e["label"] == "dot"]
        self.assertEqual([e["t"] for e in ticks], list(range(1, 17)))
        self.assertAlmostEqual(sum(e["calculation"]["raw"] for e in ticks), 325)

    def test_olaf_mana_gain_blocked_until_last_axe(self):
        enemy, = self.board("Olaf", (4, 4))
        self.hero.mana = 0
        self.cast(enemy)
        for _ in range(3):
            self.sim.gain_mana(self.hero, 5)
            self.assertEqual(self.hero.mana, 0)
            augments.basic_attack(self.sim, self.hero, enemy)
        self.sim.gain_mana(self.hero, 5)
        self.assertEqual(self.hero.mana, 5)

    def test_olaf_remaining_axes_transfer_to_next_target_with_mixed_scaling(self):
        first, second = self.board("Olaf", (4, 4), (4, 5), star=2)
        first.hp = 1
        self.hero.stats["ap"] = 150
        self.cast(first)
        for target in (first, second, second):
            augments.basic_attack(self.sim, self.hero, target)
        self.assertFalse(first.alive)
        self.assertEqual(self.hits(), [(first.uid, 312.5), (second.uid, 312.5), (second.uid, 312.5)])

    def test_olaf_disarm_preserves_all_three_empowered_attacks(self):
        enemy, = self.board("Olaf", (4, 4))
        self.cast(enemy)
        self.hero.status["disarm"] = 1
        self.sim.resolve_attack(self.hero, enemy, self.hero.attack_generation)
        self.assertFalse(self.hits())
        self.advance_to(1)
        for _ in range(4):
            self.sim.resolve_attack(self.hero, enemy, self.hero.attack_generation)
        self.assertEqual(self.hits(), [(enemy.uid, 165)] * 3 + [(enemy.uid, self.hero.base_ad)])

    def test_olaf_sword_scales_only_attack_damage_half_of_axe(self):
        enemy, = self.board("Olaf", (4, 4), star=3, items=["DA_Component_BFSword"])
        self.cast(enemy)
        self.sim.resolve_attack(self.hero, enemy, self.hero.attack_generation)
        self.assertAlmostEqual(self.hits()[0][1], 400 * 1.05)

    def test_olaf_weaker_copy_retains_normal_attack_during_empowerment(self):
        enemy, = self.board("Olaf", (4, 4), star=2, allies=[spec("DA_Olaf19", pos=[1, 2])])
        copy = self.sim.units[1]
        self.cast(enemy)
        self.sim.resolve_attack(copy, enemy, copy.attack_generation)
        hit, = [e for e in self.sim.events if e["kind"] == "damage" and e["source"] == copy.uid]
        self.assertAlmostEqual(hit["calculation"]["raw"], copy.stat("ad"))
        self.assertEqual(self.hero.kernel_state["augment_hero"]["axes"], 3)

    def test_renekton_solo_enters_on_first_tick_without_dive(self):
        enemy, = self.board("Renekton", (4, 4))
        self.sim.step()
        self.assertFalse(self.hero.kernel_state["augment_hero"]["waiting"])
        for status in ("untargetable", "root", "disarm"):
            self.assertNotIn(status, self.hero.status)
        self.assertFalse(any(e.get("label") == "ability" and e["target"] == enemy.uid
                             for e in self.sim.events))

    def test_renekton_waits_at_sixty_then_rescues_lowest_fraction(self):
        self.board("Renekton", (4, 4), allies=[spec(pos=[1, 1]), spec(star=3, pos=[1, 2])])
        small, large = self.sim.units[1:3]
        for ally in (small, large):
            ally.hp = .6 * ally.stat("max_hp")
        self.sim.step()
        self.assertTrue(self.hero.kernel_state["augment_hero"]["waiting"])
        small.hp *= .9
        large.hp *= .8
        self.assertLess(small.hp, large.hp)
        self.sim.step()
        self.assertFalse(small.shields)
        self.assertEqual(sum(value for _, value in large.shields), 200)

    def test_renekton_shield_scales_with_ap_and_expires_without_retriggering(self):
        self.board("Renekton", (0, 0), allies=[spec(pos=[1, 2])], star=2,
                   items=["DA_Component_NeedlesslyLargeRod"])
        ally = self.sim.units[1]
        ally.hp /= 2
        self.sim.step()
        self.hero.next_action = 1000
        self.advance_to(6)
        shield, = ally.shields
        self.assertAlmostEqual(shield[1], 330)
        self.advance_to(6.02)
        self.assertFalse(ally.shields)

    def join_solo(self):
        self.sim.invoke(self.hero, "on_tick")
        self.hero.next_action = 1000
        self.assertFalse(self.hero.kernel_state["augment_hero"]["waiting"])

    def test_renekton_stun_suppresses_only_hits_during_stun(self):
        enemy, = self.board("Renekton", (4, 4))
        self.join_solo()
        self.cast(enemy)
        self.advance_to(.1)
        self.hero.status["stun"] = .55
        self.advance_to(1.1)
        hits = [e["t"] for e in self.sim.events if e["kind"] == "damage" and e["source"] == self.hero.uid]
        self.assertEqual(hits, [.01, .6, .8, 1])

    def test_renekton_remaining_hits_do_not_transfer_after_kill(self):
        first, second = self.board("Renekton", (4, 4), (4, 2))
        self.join_solo()
        first.hp = 1
        self.cast(first)
        self.advance_to(1.1)
        self.assertFalse(first.alive)
        self.assertEqual(self.hits(), [(first.uid, 50)])
        self.assertEqual(second.hp, second.stat("max_hp"))

    def test_sett_spares_target_at_exactly_fourteen_percent(self):
        enemy, = self.board("Sett", (4, 4))
        enemy.stats.update(armor=0, max_hp=1000)
        enemy.hp = 355 + 140
        self.cast(enemy)
        self.assertEqual(enemy.hp, 140)
        self.assertTrue(enemy.alive)

    def test_sett_execution_hits_behind_target_only(self):
        enemy, behind, front = self.board("Sett", (4, 4), (4, 5), (4, 2))
        enemy.stats.update(armor=0, max_hp=1000)
        enemy.hp = 355 + 139
        self.cast(enemy)
        self.assertFalse(enemy.alive)
        self.assertEqual(self.hits(), [(enemy.uid, 355), (behind.uid, 100)])
        self.assertEqual(front.hp, front.stat("max_hp"))

    def test_sett_cascade_requires_a_final_death(self):
        sim = Combat([[spec()], [spec('DA_Olaf19'), spec('DA_Ashe19', pos=[2, 3])]],
                     augments=[[HEROES['DA_Sett19']], []], seed=0)
        sett, olaf, ashe = sim.units
        before = ashe.hp
        olaf.hp = 300
        sim.invoke(sett, 'on_cast', olaf)
        self.assertTrue(olaf.alive)
        self.assertAlmostEqual(olaf.hp, olaf.stat('max_hp') / 9)
        self.assertEqual(ashe.hp, before)
        olaf.hp = 300
        sim.invoke(sett, 'on_cast', olaf)
        self.assertFalse(olaf.alive)
        self.assertLess(ashe.hp, before)

    def test_sett_shield_keeps_target_above_execute_threshold(self):
        enemy, = self.board("Sett", (4, 4))
        enemy.stats.update(armor=0, max_hp=1000)
        enemy.hp = 455
        self.sim.shield(enemy, 50)
        self.cast(enemy)
        self.assertEqual(enemy.hp, 150)
        self.assertTrue(enemy.alive)

    def test_sett_direct_kill_does_not_launch_execute_cascade(self):
        enemy, behind = self.board("Sett", (4, 4), (4, 5))
        enemy.hp = 1
        self.cast(enemy)
        self.assertFalse(enemy.alive)
        self.assertEqual(behind.hp, behind.stat("max_hp"))
        self.assertFalse(any(e.get("label") == "augment_execute" for e in self.sim.events))

    def test_sett_two_star_corpse_hit_can_execute_a_second_unit(self):
        enemy, behind = self.board("Sett", (4, 4), (4, 5), star=2)
        for unit, damage in ((enemy, 535), (behind, 150)):
            unit.stats.update(armor=0, max_hp=1000)
            unit.hp = damage + 100
        self.cast(enemy)
        self.assertEqual(self.hits(), [(enemy.uid, 535), (behind.uid, 150)])
        executed = [e["target"] for e in self.sim.events if e.get("label") == "augment_execute"]
        self.assertEqual(executed, [enemy.uid, behind.uid])
