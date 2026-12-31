from training.runner import freeze
"""Reference timing conformance and phase scheduling regression tests."""
import ast
import hashlib
from html.parser import HTMLParser
import importlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from env.combat.engine import Combat
from training.constraints import validate_policy
from env.tests.test_combat import spec
from env.combat.timing import POLICY, PROFILES, audit

from env.lib.paths import ROOT


class TimelineParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.name = None
        self.swings = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if 'data-row' in attrs:
            self.rows.append(attrs)
            self.name = attrs.get('data-name')
        if 'data-swings' in attrs:
            self.swings[self.name] = json.loads(attrs['data-swings'])


class EffectDeadlineTests(unittest.TestCase):
    def duel(self, attacker, defender, dt):
        sim = Combat([[attacker], [defender]], dt=dt, traits=False, max_time=16)
        for unit in sim.units:
            unit.next_action = 20
        return sim

    def test_vayne_can_tumble_on_first_hit_at_four_seconds(self):
        sim = self.duel(spec('DA_Vayne19'), spec('DA_Garen19'), .02)
        vayne, attacker = sim.units
        for t in (.56, 4.54, 4.56):
            while sim.t < t:
                sim.step()
            sim.damage(attacker, vayne, 10, 'true')
        self.assertEqual([e['t'] for e in sim.events if e['kind'] == 'move'], [.56, 4.56])

    def test_kayle_sword_count_closes_with_the_range_buff(self):
        sim = self.duel(spec('DA_Kayle19'), spec('DA_Garen19', 3), .02)
        kayle, target = sim.units
        sim.t = .56
        base_range = kayle.stat('range')
        sim.invoke(kayle, 'on_cast', target)
        for t in (5.04, 5.06):
            while sim.t < t:
                sim.step()
            sim.resolve_attack(kayle, target, kayle.attack_generation)
        self.assertEqual(kayle.stat('range'), base_range)
        self.assertEqual(kayle.champion_state['swords'], 1)

    def test_jewel_cooldown_allows_each_half_second_poison_tick(self):
        teemo = spec('DA_Teemo19', items=['DA_Artifact_BlightingJewel'])
        sim = self.duel(teemo, spec('DA_Garen19', 3), .02)
        unit, target = sim.units
        sim.t = .14
        sim.invoke(unit, 'on_attack', target)
        events = sim.run()['events']
        ticks = [e['t'] for e in events if e.get('label') == 'dot']
        self.assertEqual(len(ticks), 30)
        self.assertEqual([e['t'] for e in events if e.get('stat') == 'mr'], ticks)

    def test_bramble_retaliates_at_cooldown_boundary(self):
        garen = spec('DA_Garen19', 3, items=['DA_BrambleVest'])
        sim = self.duel(spec('DA_Jax19'), garen, .02)
        unit, target = sim.units
        for sim.t in (.78, 2.76, 2.78):
            sim.resolve_attack(unit, target, unit.attack_generation)
        self.assertEqual([e['t'] for e in sim.events if e.get('label') == 'item'], [.78, 2.78])

    def test_gragas_bonus_excludes_attack_at_expiry(self):
        sim = self.duel(spec('DA_Gragas19'), spec('DA_Garen19', 3), .04)
        unit, target = sim.units
        sim.t = .56
        sim.invoke(unit, 'on_cast', target)
        for deadline in (5.52, 5.56):
            while sim.t < deadline:
                sim.step()
            sim.resolve_attack(unit, target, unit.attack_generation)
        self.assertEqual([e['t'] for e in sim.events if e.get('label') == 'ability'], [5.52])


class TimingTests(unittest.TestCase):
    def test_cast_mana_lock_ends_on_exact_step_with_overflow(self):
        from env.combat.timing import begin_cast

        for name, start, duration in [('Lulu', .14, 1), ('Sett', 1.08, 1.2)]:
            with self.subTest(name=name):
                sim = Combat([[spec('DA_' + name + '19')], [spec()]], traits=False, dt=.01)
                actor = sim.units[0]
                actor.mana = 0
                actor.kernel_state['mana_overflow_bank'] = 4
                sim.t = start
                begin_cast(sim, actor)
                sim.t = round(start + duration - sim.dt, 8)
                self.assertEqual(sim.gain_mana(actor, 1), 0)
                sim.t = round(start + duration, 8)
                self.assertEqual(sim.gain_mana(actor, 1), 1)
                self.assertEqual(actor.mana, 5)

    def test_attack_deadlines_do_not_slip_a_step_when_equipment_is_reordered(self):
        bows = ['DA_LastWhisper', 'DA_LastWhisperRadiant']
        for order in (bows, bows[::-1]):
            with self.subTest(order=order):
                gear = ['DA_Artifact_TitanicHydra', *order]
                sim = Combat([[spec('DA_Mordekaiser19', items=gear)], [spec('DA_Taric19', 3)]],
                             stage=4, seed=4, max_time=6)
                events = [e for e in sim.run()['events'] if e['source'] == '0:0']
                self.assertEqual([e['t'] for e in events if e['kind'] == 'attack_start'],
                                 [.05, 1.05, 2.05, 3.05, 4.05, 5.05])
                self.assertEqual([e['t'] for e in events if e['kind'] == 'cast'], [5.6])

    def test_action_unlock_and_attack_cooldown_use_the_same_clock(self):
        for key in ('next_action', 'attack_ready_at'):
            for deadline, expected in ((.1 + .2, .3), (.30001, .35)):
                with self.subTest(key=key, deadline=deadline):
                    sim = Combat([[spec('DA_Mordekaiser19')], [spec()]], traits=False)
                    actor, enemy = sim.units
                    enemy.next_action = 1
                    setattr(actor, key, deadline)
                    while sim.t < .35:
                        sim.step()
                    self.assertEqual([e['t'] for e in sim.events if e['kind'] == 'attack_start'], [expected])

    def test_scheduled_hit_sees_only_unexpired_shields_and_buffs(self):
        for duration, expected_loss in ((.05, 100), (.10, 25)):
            with self.subTest(duration=duration):
                sim = Combat([[spec()], [spec()]], traits=False)
                attacker, victim = sim.units
                attacker.next_action = victim.next_action = 1
                sim.shield(victim, 25, duration)
                sim.buff(victim, 'durability', .5, duration)
                initial = victim.hp
                sim.later(.05, lambda: sim.damage(attacker, victim, 100, 'true'))
                sim.step()
                self.assertAlmostEqual(initial - victim.hp, expected_loss)

    def test_expired_max_health_is_clamped_before_scheduled_damage(self):
        sim = Combat([[spec()], [spec()]], traits=False)
        attacker, victim = sim.units
        attacker.next_action = victim.next_action = 1
        initial = victim.hp
        sim.buff(victim, 'max_hp', 150, .05)
        victim.hp += 150
        sim.later(.05, lambda: sim.damage(attacker, victim, 100, 'true'))
        sim.step()
        self.assertAlmostEqual(victim.hp, initial - 100)

    def fixture(self, champion='DA_Elise19', dt=.01, **options):
        sim = Combat([[spec(champion)], [spec('DA_Alistar19', 3)]], traits=False,
                     dt=dt, snapshot_interval=.25, max_time=10, **options)
        actor, enemy = sim.units
        enemy.next_action = 1000
        enemy.stats.update(max_hp=1e9, armor=0, mr=0)
        enemy.hp = 1e9
        actor.stats['crit'] = 0
        actor.mana = 0
        return sim, actor, enemy

    def advance(self, sim, time):
        while sim.t < time - 1e-8:
            sim.step()

    def test_every_champion_maps_and_every_reported_timing_is_applied(self):
        self.assertEqual(audit()['errors'], [])
        self.assertEqual(len(PROFILES), 94)
        raw = {row['characterId']: row for row in json.loads((ROOT.parent / 'data/rules/sources/timing/champions.data.json').read_text())}
        for cid, row in PROFILES.items():
            self.assertEqual(row['cast'], raw[row['source_id']]['cast'])
            module = importlib.import_module('env.combat.champions.' + row['module'])
            for key, value in row['plan_locks'].items():
                self.assertEqual(module.PLAN[key], value, (cid, key))
        self.assertEqual(len(POLICY['changes']), 18)
        self.assertEqual(POLICY['matching_effective_numeric_fields_before'], 238)
        self.assertEqual(len(POLICY['unreported_effect_fields']), 26)

    def test_pinned_timing_source_hashes(self):
        directory = ROOT.parent / 'data/rules/sources/timing'
        manifest = json.loads((directory / 'manifest.data.json').read_text())
        for name, source in manifest['sources'].items():
            self.assertEqual(hashlib.sha256((directory / name).read_bytes()).hexdigest(), source['sha256'])

    def test_site_attack_plot_matches_fraction_of_attack_period(self):
        parser = TimelineParser()
        parser.feed((ROOT.parent / 'data/rules/sources/timing/cast_timelines.html').read_text())
        self.assertEqual(len(parser.rows), 94)
        first = parser.swings['elise elise'][0]
        profile = PROFILES['DA_Elise19']['cast']
        self.assertAlmostEqual(first[1] - first[0], profile['attackLaunchFraction'] / .6, delta=.006)
        self.assertAlmostEqual(first[2] - first[0], profile['attackUnlockFraction'] / .6, delta=.006)

    def test_attack_damage_and_mana_wait_for_launch(self):
        sim, actor, enemy = self.fixture()
        before = enemy.hp
        sim.step()
        start = next(e for e in sim.events if e['kind'] == 'attack_start' and e['source'] == actor.uid)
        self.assertEqual(actor.attacks, 0)
        self.assertEqual(actor.mana, 0)
        self.assertEqual(enemy.hp, before)
        self.advance(sim, .42)
        self.assertEqual(actor.attacks, 0)
        self.advance(sim, .43)
        self.assertEqual(actor.attacks, 1)
        self.assertEqual(actor.mana, 5)
        self.assertLess(enemy.hp, before)
        attack = next(e for e in sim.events if e['kind'] == 'attack' and e['source'] == actor.uid)
        self.assertEqual(attack['parent_event_id'], start['id'])

    def test_no_attack_lock_cancels_an_unlaunched_attack(self):
        sim, actor, _ = self.fixture(attack_cast_lock='none')
        sim.step()
        actor.mana = actor.stat('max_mana')
        sim.step()
        self.assertEqual(actor.casts, 1)
        self.assertIsNone(actor.attack_launch_id)
        self.advance(sim, .5)
        self.assertEqual(actor.attacks, 0)

    def test_shorter_recovery_keeps_launch_and_halves_remaining_delay(self):
        sim, actor, _ = self.fixture(attack_cast_lock='half_recovery')
        sim.step()
        start = next(e for e in sim.events if e['kind'] == 'attack_start')
        midpoint = start['t'] + (start['launch_delay'] + start['action_unlock_delay']) / 2
        actor.mana = actor.stat('max_mana')
        self.advance(sim, midpoint - sim.dt)
        self.assertEqual((actor.attacks, actor.casts), (1, 0))
        sim.step()
        self.assertEqual(actor.casts, 1)
        self.assertAlmostEqual(sim.t, midpoint, delta=sim.dt)

    def test_cast_lock_variants_preserve_other_action_gates(self):
        for mode in ('half_recovery', 'none'):
            for gate in ('stun', 'mana', 'move', 'cast'):
                with self.subTest(mode=mode, gate=gate):
                    sim, actor, _ = self.fixture(attack_cast_lock=mode)
                    sim.step()
                    actor.mana = actor.stat('max_mana')
                    if gate == 'stun':
                        actor.status['stun'] = 1.
                    elif gate == 'mana':
                        actor.mana_locked_until = 1.
                    else:
                        actor.action_kind = gate
                    self.advance(sim, .60)
                    self.assertEqual(actor.casts, 0)

    def test_cast_begins_after_attack_unlock_without_waiting_full_cycle(self):
        sim, actor, _ = self.fixture()
        sim.step()
        actor.mana = actor.stat('max_mana')
        self.advance(sim, .63)
        self.assertEqual(actor.casts, 0)
        self.advance(sim, .64)
        self.assertEqual(actor.casts, 1)
        cast = next(e for e in sim.events if e['kind'] == 'cast' and e['source'] == actor.uid)
        self.assertLess(cast['t'], 1 / .6)
        self.assertAlmostEqual(actor.attack_ready_at, cast['t'] + .929)

    def test_stun_during_windup_cancels_pending_attack(self):
        for duration in (.1, 1):
            with self.subTest(duration=duration):
                sim, actor, enemy = self.fixture()
                sim.step()
                sim.cc(actor, 'stun', duration)
                before = enemy.hp
                self.advance(sim, .5)
                self.assertEqual(actor.attacks, 0)
                self.assertEqual(actor.mana, 0)
                self.assertEqual(enemy.hp, before)

    def test_ahri_precise_first_effect_and_action_unlock(self):
        sim, actor, _ = self.fixture('DA_19_Ahri')
        actor.mana = actor.stat('max_mana')
        sim.step()
        onset = sim.t
        self.assertAlmostEqual(actor.next_action - onset, .944)
        self.assertAlmostEqual(actor.mana_locked_until - onset, .944)
        self.advance(sim, .53)
        effect = next(e for e in sim.events if e['kind'] == 'cast_effect' and e['source'] == actor.uid)
        self.assertAlmostEqual(effect['t'] - onset, .516, delta=sim.dt)

    def test_thresh_channel_extends_action_lock_beyond_cast_animation(self):
        sim, actor, _ = self.fixture('DA_Thresh19')
        actor.mana = actor.stat('max_mana')
        sim.step()
        self.assertEqual(actor.module.PLAN['cast_seconds'], 1)
        self.assertEqual(actor.module.PLAN['channel_seconds'], 3)
        self.assertAlmostEqual(actor.next_action - sim.t, 4)
        self.advance(sim, 3.99)
        self.assertFalse(any(e['kind'] == 'attack_start' and e['source'] == actor.uid for e in sim.events))

    def test_overheal_during_cast_does_not_extend_spell_shield_mana_lock(self):
        for tier in ("I", "II", "III"):
            with self.subTest(tier=tier):
                sim = Combat([[spec('DA_Braum19')], [spec('DA_Garen19', 3)]], traits=False,
                             augments=[['DA_CelestialBlessing' + tier], []])
                actor, enemy = sim.units
                enemy.next_action = 10
                sim.gain_mana(actor, actor.stat('max_mana') - actor.mana + 5)
                self.advance(sim, 1.5)
                self.assertGreater(len(actor.shields), 1)
                self.assertEqual(sim.gain_mana(actor, 5), 0)
                amount = actor.shields[0][1]
                sim.damage(enemy, actor, amount, 'true')
                self.assertGreater(sum(s[1] for s in actor.shields), 0)
                self.assertAlmostEqual(actor.mana, 5 + .04 * amount)
                self.assertEqual(sim.gain_mana(actor, 5), 5)
                self.assertEqual(sum(e['kind'] == 'mana_unlock' for e in sim.events), 1)

    def test_spell_shield_break_unlocks_while_foreign_shield_remains(self):
        for champion, profile in PROFILES.items():
            if profile['lock_mode'] != 'shield':
                continue
            with self.subTest(champion=champion):
                sim, actor, _ = self.fixture(champion)
                actor.mana = actor.stat('max_mana')
                sim.step()
                self.assertEqual(sim.gain_mana(actor, 5), 0)
                cast = actor.kernel_state['cast_timing']
                self.advance(sim, max(1, cast['action_end']))
                tracked = cast['shields']
                self.assertTrue(tracked)
                self.assertEqual(sim.gain_mana(actor, 5), 0)
                sim.shield(actor, 100, 10)
                for shield in tracked:
                    shield[1] = 0
                self.assertEqual(sim.gain_mana(actor, 5), 5)
                self.assertTrue(any(shield[1] > 0 for shield in actor.shields))
                self.assertTrue(any(e['kind'] == 'mana_unlock' for e in sim.events))

    def test_shield_break_does_not_unlock_before_animation_ends(self):
        sim, actor, _ = self.fixture('DA_Taric19')
        actor.mana = actor.stat('max_mana')
        sim.step()
        self.advance(sim, .3)
        for shield in actor.kernel_state['cast_timing']['shields']:
            shield[1] = 0
        self.assertEqual(sim.gain_mana(actor, 5), 0)
        self.advance(sim, .79)
        self.assertEqual(sim.gain_mana(actor, 5), 5)

    def test_gragas_retains_timed_buff_lock_without_invented_shield(self):
        sim, actor, _ = self.fixture('DA_Gragas19')
        actor.mana = actor.stat('max_mana')
        sim.step()
        self.advance(sim, 1)
        self.assertEqual(PROFILES[actor.cid]['lock_mode'], 'effect')
        self.assertFalse(actor.shields)
        self.assertEqual(sim.gain_mana(actor, 5), 0)
        self.assertAlmostEqual(actor.mana_locked_until, 5.01)

    def test_accepted_timing_is_frozen_but_unreported_effect_is_editable(self):
        with tempfile.TemporaryDirectory() as temporary:
            candidate = Path(temporary) / 'env'
            freeze(ROOT, candidate.parent)
            path = candidate / 'combat/champions/da_garen19.py'
            text = path.read_text()
            text = text.replace("'timing_status': 'accepted_tftraits_reference'", "'timing_status': 'accepted_tftraits_reference', 'effect_seconds': 1.5")
            path.write_text(text)
            self.assertEqual(validate_policy(ROOT, candidate), [])
            path = candidate / 'combat/champions/da_jax19.py'
            path.write_text(path.read_text().replace("'effect_seconds': 0.42", "'effect_seconds': 0.5"))
            self.assertTrue(any('accepted reference timing' in v for v in validate_policy(ROOT, candidate)))


if __name__ == '__main__':
    unittest.main()
