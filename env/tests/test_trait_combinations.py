"""Cross-trait bonuses on fieldable Set 19 boards."""
import unittest

from env.combat.engine import Combat
from env.tests.test_combat import spec
from env.tests.test_emblem_traits import fight
from env.tests.test_mechanics import advance, fixture


class TraitCombinations(unittest.TestCase):
    def test_bramble_uses_post_hit_missing_health_for_slayer_healing(self):
        sim = fight([('Vi', ['DA_Mosher19_Emblem', 'DA_BrambleVest']), ('Braum', []), ('Yasuo', [])])
        vi, _, _, enemy = sim.units
        vi.pos, enemy.pos = (3, 3), (4, 3)
        hp, vamp = vi.hp, vi.stat('vamp')
        lost = sim.damage(enemy, vi, 300, 'true', label='attack')
        retaliation = enemy.stat('max_hp') - enemy.hp
        self.assertGreater(retaliation, 0)
        self.assertAlmostEqual(vi.hp, hp - lost + retaliation * (vamp + .08 * lost / hp))

    def test_deferred_loss_triggers_synthwave_on_the_crossing_tick(self):
        holder = spec('DA_Garen19', items=['DA_Artifact_DeathsDefiance'])
        sim = Combat([[holder], [spec()]])
        garen, enemy = sim.units
        garen.next_action = enemy.next_action = 10
        garen.hp -= 100
        sim.heal(garen, 100)
        sim.damage(enemy, garen, .8 * garen.hp, 'true')
        advance(sim, 2.45)
        self.assertFalse(garen.shields)
        advance(sim, 2.5)
        self.assertEqual(garen.shields, [[6.5, 40]])
        advance(sim, 4)
        self.assertEqual(garen.shields, [[6.5, 40]])

    def test_missing_health_traits_refresh_before_another_hit_on_the_same_step(self):
        sim = fight([('Vi', ['DA_Mosher19_Emblem', 'DA_Artifact_DeathsDefiance']),
                     ('Braum', []), ('Yasuo', [])])
        vi, _, _, enemy = sim.units
        for unit in sim.units:
            unit.next_action = 10
        base_as, base_vamp = vi.stat('as'), vi.stat('vamp')
        sim.damage(enemy, vi, 500, 'true')
        observed = []

        def capture():
            observed.append((1 - vi.hp / vi.stat('max_hp'), vi.stat('durability'),
                             vi.stat('as'), vi.stat('vamp')))

        sim.later(.25, capture)
        advance(sim, .25)
        sim.heal(vi, vi.stat('max_hp'))
        capture()
        self.assertGreater(observed[0][0], 0)
        self.assertEqual(observed[1][0], 0)
        for missing, durability, speed, vamp in observed:
            with self.subTest(missing=missing):
                self.assertAlmostEqual(durability, .18 + .07 * missing)
                self.assertAlmostEqual(speed, base_as + vi.base_as * .2 * missing)
                self.assertAlmostEqual(vamp, base_vamp + .08 * missing)

    def test_last_bodyguard_death_removes_defense_before_kill_damage(self):
        for side in (0, 1):
            with self.subTest(side=side):
                team = [spec('DA_Jax19', pos=[0, 3]), spec('DA_Kennen19', pos=[0, 2]),
                        spec('DA_Senna19', pos=[3, 3])]
                enemy = [spec('DA_Jhin19', 3, ['DA_Artifact_LudensTempest'])]
                sim = Combat([team, enemy] if side == 0 else [enemy, team], seed=1)
                carry = sim.living(side)[2]
                hits = [e for e in sim.run()['events'] if e.get('label') == 'item'
                        and e['kind'] == 'damage' and e['target'] == carry.uid]
                self.assertEqual([e['calculation']['base_resistance'] for e in hits], [50, 35])

    def test_emblems_convert_current_stats_at_queued_hit_time(self):
        gear = ['DA_Evenshroud', 'DA_Bodyguard19_Emblem', 'DA_Juggernaut19_Emblem']
        for order in (gear, gear[::-1]):
            with self.subTest(items=order):
                sim = Combat([[spec('DA_Senna19', items=order)], [spec()]], traits=False)
                holder, enemy = sim.units
                holder.next_action = enemy.next_action = 20
                sim.buff(holder, 'max_hp', 500, 15)
                observed = []

                def check_stats():
                    observed.append(sim.t)
                    self.assertAlmostEqual(holder.stat('ad'), holder.base_ad * (1 + .002 * holder.stat('armor')))
                    self.assertAlmostEqual(holder.stat('ap'), 100 + .2 * holder.stat('mr'))
                    self.assertAlmostEqual(holder.stat('amp'), .05 * holder.stat('max_hp') / 1000)

                for t in (14.95, 15, 15.05):
                    sim.later(t, check_stats)
                advance(sim, 15.05)
                self.assertEqual(observed, [14.95, 15, 15.05])

    def test_swiftstriker_and_clockwork_keep_independent_deadlines(self):
        team = [spec('DA_Bard19'), spec('DA_Jax19', pos=[0, 1])]
        sim = Combat([team, [spec()]], dt=.24, augments=[['DA_ClockworkAccelerator'], []])
        for unit in sim.units:
            unit.next_action = 20
        advance(sim, 10.2)
        for rule, expected in (
            ('traits.DA_Swiftstriker19.periodic', [2.16, 4.08, 6, 8.16, 10.08]),
            ('augments.DA_ClockworkAccelerator.periodic', [3.12, 6, 9.12]),
        ):
            with self.subTest(rule=rule):
                times = [e['t'] for e in sim.events if e['kind'] == 'buff'
                         and e['source'] == '0:0' and e['rule_id'] == rule]
                self.assertEqual(times, expected)

    def test_jazz_counts_swiftstriker_and_only_distinct_bodyguards(self):
        # Bard and Jax activate Swiftstriker. A second Jax cannot add Bodyguard.
        for fourth, bonus in [('Jax', .02), ('Kennen', .03)]:
            with self.subTest(fourth=fourth):
                names = ['Bard', 'Galio', 'Jax', fourth, 'Lux']
                sim, _, _ = fixture(names, [(4, 2)], traits=True)
                active = sim.active_traits[0]
                self.assertEqual(active['DA_Jazz19']['tier'], 2)
                self.assertEqual(active['DA_Swiftstriker19']['tier'], 2)
                self.assertEqual('DA_Bodyguard19' in active, fourth == 'Kennen')
                for unit in sim.living(0):
                    self.assertAlmostEqual(unit.stat('amp'), bonus)
                    self.assertAlmostEqual(unit.stat('max_hp'), unit.stats['max_hp'] * (1 + bonus))

    def test_kda_shields_include_frontman_team_health(self):
        def board(last):
            roster = [('Leona', 2), ('Lillia', 2), ('Gragas', 1), ('Elise', 1), (last, 1)]
            allies = [spec(f'DA_{name}19', star=star, pos=[0, i])
                      for i, (name, star) in enumerate(roster)]
            return Combat([allies, [spec()]])

        control, combined = board('Bard'), board('Galio')
        self.assertNotIn('DA_Frontman19', control.active_traits[0])
        self.assertEqual(combined.active_traits[0]['DA_Frontman19']['tier'], 2)
        for sim in (control, combined):
            self.assertEqual(sim.active_traits[0]['DA_KDA19']['tier'], 5)
            for unit in sim.living(0)[3:]:
                self.assertFalse(unit.shields)
        for before, after in zip(control.living(0)[:3], combined.living(0)[:3]):
            self.assertAlmostEqual(after.stat('max_hp') - before.stat('max_hp'), 100)
            for unit in (before, after):
                self.assertAlmostEqual(sum(s[1] for s in unit.shields), .12 * unit.stat('max_hp'))

    def test_mosher_emblem_and_juggernaut_scale_together_without_drift(self):
        sim = fight([('Vi', ['DA_Mosher19_Emblem']), ('Braum', []), ('Yasuo', [])])
        vi, braum, yasuo = sim.living(0)
        for trait in ('DA_Mosher19', 'DA_Juggernaut19'):
            self.assertEqual(sim.active_traits[0][trait]['tier'], 2)
        for unit in sim.units:
            unit.next_action = 100
        for health, vamp, durability in [(1, .08, .18), (.5, .12, .215), (1, .08, .18)]:
            with self.subTest(health=health):
                for unit in sim.living(0):
                    unit.hp = health * unit.stat('max_hp')
                sim.step()
                self.assertAlmostEqual(vi.stat('vamp'), vamp)
                self.assertAlmostEqual(vi.stat('durability'), durability)
                self.assertAlmostEqual(braum.stat('durability'), durability)
                self.assertEqual(braum.stat('vamp'), 0)
                self.assertAlmostEqual(yasuo.stat('vamp'), vamp)
                self.assertEqual(yasuo.stat('durability'), 0)

    def test_six_arcanists_stack_with_pentakill_on_equipped_karthus(self):
        names = ['Olaf', 'Yorick', 'Annie', 'Swain', 'Vladimir', 'Mel', 'Zoe', 'Karthus']
        team = [spec(f'DA_{name}19', pos=[0 if i < 4 else 3, (i % 4) * 2])
                for i, name in enumerate(names)]
        team[0]['items'] = ['DA_WarmogsArmor', 'DA_BrambleVest']
        team[-1]['items'] = ['DA_BlueBuff', 'DA_JeweledGauntlet']
        sim = Combat([team, [spec()]])
        control = Combat([team, [spec()]], traits=False)
        self.assertEqual(sim.active_traits[0]['DA_Arcanist19']['tier'], 6)
        self.assertEqual(sim.active_traits[0]['DA_Pentakill19']['tier'], 3)
        for unit, base in zip(sim.living(0), control.living(0), strict=True):
            with self.subTest(champion=unit.cid):
                arcanist = 35 if unit.cid in ('DA_Olaf19', 'DA_Yorick19') else 80
                pentakill = 15 if unit.cid in ('DA_Olaf19', 'DA_Yorick19', 'DA_Karthus19') else 0
                self.assertAlmostEqual(unit.stat('ap') - base.stat('ap'), arcanist + pentakill)

    def test_swiftstriker_caps_while_ocean_song_keeps_healing(self):
        names = ['Ashe', 'Bard', 'Taric', 'Zoe', 'Jax', 'Kayle']
        sim, ashe, _ = fixture(names, [(4, 2)], traits=True, state={'ocean_song_empowered': True})
        self.assertEqual(sim.active_traits[0]['DA_OceanSong19']['tier'], 3)
        self.assertEqual(sim.active_traits[0]['DA_Swiftstriker19']['tier'], 4)
        taric = sim.living(0)[2]
        ashe.hp /= 2
        taric.hp /= 2
        for t, stacks, heals in [(2.1, 1, 0), (3.1, 1, 1), (10.1, 5, 3), (12.1, 5, 4)]:
            with self.subTest(t=t):
                advance(sim, t)
                self.assertAlmostEqual(ashe.stat('as') / ashe.base_as, 1.10 + .25 + .15 * stacks)
                self.assertAlmostEqual(ashe.hp / ashe.stat('max_hp'), .5 + .02 * heals)
                self.assertAlmostEqual(taric.stat('as') / taric.base_as, 1.10)
                self.assertAlmostEqual(taric.hp / taric.stat('max_hp'), .5)

    def test_trickshot_applies_amp_once_and_defenses_per_recipient(self):
        for armor, amp, crit in [(100, 0, 0), (0, .5, 0), (100, .5, 1)]:
            with self.subTest(armor=armor, amp=amp, crit=crit):
                sim, u, enemies = fixture(['Gnar', 'Draven', 'Kaisa', 'TwistedFate'],
                                          [(4, 2), (4, 3), (6, 5)], traits=True)
                primary, near, far = enemies
                primary.stats['armor'] = armor
                near.stats['armor'] = 100
                u.stats.update(amp=amp, crit=crit)
                near_hp, far_hp = near.hp, far.hp
                sim.damage(u, primary, 100, label='attack')
                damage = 100 * (1 + amp) * (u.stat('crit_mult') if crit else 1)
                self.assertAlmostEqual(near_hp - near.hp, damage * .30 / 2)
                self.assertAlmostEqual(far_hp - far.hp, damage * .30 ** 2)

    def test_trickshot_respects_targeting_for_each_bounce(self):
        for status, label, skip in [('untargetable', 'attack', True),
                                    ('untargetable', 'ability', True),
                                    ('attack_untargetable', 'attack', True),
                                    ('attack_untargetable', 'ability', False)]:
            with self.subTest(status=status, label=label):
                sim, u, enemies = fixture(['Gnar', 'Draven'], [(4, 2), (4, 3), (6, 5)], traits=True)
                primary, near, far = enemies
                sim.cc(near, status, 1)
                sim.damage(u, primary, 100, label=label)
                hits = [e['target'] for e in sim.events if e.get('label') == 'ricochet']
                self.assertEqual(hits, [far.uid if skip else near.uid])

    def test_trickshot_bounce_can_trigger_pentakill_execute(self):
        for last, execute in [('Lux', False), ('Olaf', True)]:
            with self.subTest(last=last):
                names = ['Gnar', 'Karthus', 'Vayne', last]
                sim, gnar, enemies = fixture(names, [(4, 2), (4, 3), (6, 5)], traits=True)
                primary, near, far = enemies
                near.hp = far.hp = .1 * near.stat('max_hp') + 10
                initial = near.hp
                sim.damage(gnar, primary, 100, 'physical', label='attack')
                self.assertEqual(far.hp, initial)
                self.assertEqual(near.hp, 0 if execute else initial - 22)
                ghouls = [u for u in sim.living(0) if u.cid == 'PentakillGhoul']
                self.assertEqual(len(ghouls), int(execute))

    def test_trickshot_focus_fire_on_exposed_kennen_uses_each_attack_roll(self):
        from env.tests.test_hero_matchups import STAGES, lineup

        attackers, left = lineup('Sett', 6, 0)
        defenders, right = lineup('Kennen', 6, 1)
        sim = Combat([attackers, defenders], stage=STAGES[6], seed=196, augments=[left, right])
        kennen = next(u for u in sim.living(1) if u.cid == 'DA_Kennen19')
        events = sim.run()['events']
        hits = [e for e in events if e.get('label') == 'ricochet' and e['target'] == kennen.uid]
        self.assertEqual(len({e['source'] for e in hits}), 2)
        for hit in hits:
            original = events[hit['parent_event_id']]
            self.assertEqual(original['source'], hit['source'])
            roll = original['calculation']
            self.assertAlmostEqual(hit['calculation']['raw'], .22 * roll['raw'] * roll['crit_multiplier'])

    def test_prodigy_heal_targets_lowest_fraction_and_updates_juggernaut(self):
        names = ['Ekko', 'Janna', 'Lux', 'Alune', 'Neeko', 'Braum']
        sim, ekko, enemies = fixture(names, [(4, 2)], traits=True)
        self.assertEqual(sim.active_traits[0]['DA_Prodigy19']['tier'], 5)
        neeko, braum = sim.living(0)[-2:]
        neeko.hp = .5 * neeko.stat('max_hp')
        braum.hp = .4 * braum.stat('max_hp')
        self.assertLess(neeko.hp, braum.hp)
        sim.step()
        self.assertAlmostEqual(braum.stat('durability'), .18 + .07 * .6)
        before = braum.hp
        sim.damage(ekko, enemies[0], 100, 'magic', label='ability')
        sim.step()
        self.assertAlmostEqual(neeko.hp, .5 * neeko.stat('max_hp'))
        self.assertAlmostEqual(braum.hp, before + 10)
        missing = 1 - braum.hp / braum.stat('max_hp')
        self.assertAlmostEqual(braum.stat('durability'), .18 + .07 * missing)
