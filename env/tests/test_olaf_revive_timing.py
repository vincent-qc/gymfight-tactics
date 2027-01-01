"""Olaf's revival, enemy target selection and passive drain."""
import unittest

from env.combat.distributions import lognormal
from env.combat.engine import Combat
from env.tests.test_combat import spec
from env.tests.test_olaf_decay import duel
from env.tests.test_mechanics import advance


def two_targets(attacker, row):
    sim = Combat([[spec('DA_Olaf19'), spec('DA_Taric19', pos=[row, 3])],
                  [spec(attacker)]], traits=False)
    olaf, taric, enemy = sim.units
    taric.next_action = 10
    return sim, olaf, taric, enemy


class OlafReviveTimingTests(unittest.TestCase):
    def test_revival_redirects_a_ready_attack_but_not_a_spell(self):
        for casting in (False, True):
            with self.subTest(casting=casting):
                sim, olaf, taric, enemy = two_targets('DA_Ashe19', 1)
                enemy.mana = enemy.stat('max_mana') if casting else 0
                sim.damage(enemy, olaf, olaf.hp, 'true')
                sim.step()
                kind = 'cast' if casting else 'attack_start'
                self.assertEqual([e['target'] for e in sim.events if e['kind'] == kind],
                                 [olaf.uid if casting else taric.uid])

    def test_in_range_attacker_does_not_switch_during_cooldown(self):
        sim, olaf, taric, enemy = two_targets('DA_Ashe19', 1)
        enemy.attack_ready_at = 1
        sim.damage(enemy, olaf, olaf.hp, 'true')
        advance(sim, 1)
        self.assertEqual([e['target'] for e in sim.events if e['kind'] == 'attack_start'],
                         [olaf.uid])

    def test_ready_melee_attacker_switches_to_the_backline(self):
        sim, olaf, taric, enemy = two_targets('DA_Sett19', 3)
        sim.damage(enemy, olaf, olaf.hp, 'true')
        advance(sim, 1)
        self.assertEqual([e['target'] for e in sim.events if e['kind'] == 'attack_start'],
                         [taric.uid])
        self.assertTrue(olaf.alive)

    def test_late_chase_allows_reacquisition_before_olaf_can_act(self):
        sim, olaf, taric, enemy = two_targets('DA_Sett19', 3)
        enemy.next_action = .25
        self.assertEqual(enemy.target, olaf.uid)
        sim.damage(enemy, olaf, olaf.hp, 'true')
        advance(sim, .25)
        self.assertEqual(enemy.target, taric.uid)
        self.assertEqual(enemy.action_kind, 'move')
        self.assertEqual(sim.nearest(enemy)[0], olaf)
        advance(sim, 1.5)
        self.assertTrue(any(e['kind'] == 'attack_start' and e['target'] == olaf.uid
                            for e in sim.events))
        self.assertEqual(olaf.action_kind, 'revive')

    def test_attack_already_started_can_hit_during_refill(self):
        sim, olaf, taric, enemy = two_targets('DA_Ashe19', 3)
        olaf.next_action = 10
        sim.step()
        self.assertIsNotNone(enemy.attack_launch_id)
        sim.damage(enemy, olaf, olaf.hp, 'true')
        self.assertEqual(sim.basic_attack_targets(enemy), [taric])
        advance(sim, .85)
        self.assertEqual(enemy.attacks, 1)
        self.assertLess(olaf.hp, olaf.stat('max_hp'))

    def test_sole_target_stays_available_on_revival(self):
        sim = duel()
        olaf, enemy = sim.units
        sim.damage(enemy, olaf, olaf.hp, 'true')
        self.assertEqual(sim.basic_attack_targets(enemy), [olaf])
        sim.step()
        self.assertEqual(enemy.action_kind, 'move')

    def test_retarget_prior_is_independent_of_action_lock(self):
        sim = Combat([[spec('DA_Olaf19'), spec('DA_Taric19', pos=[3, 3])],
                      [spec()]], traits=False, domain_randomization=True,
                     priors={'DA_Olaf19': {'revive_retarget_seconds': lognormal(.2)}})
        olaf, taric, enemy = sim.units
        enemy.next_action = taric.next_action = 10
        sim.damage(enemy, olaf, olaf.hp, 'true')
        advance(sim, .15)
        self.assertEqual(sim.basic_attack_targets(enemy), [taric])
        sim.step()
        self.assertEqual(sim.basic_attack_targets(enemy)[0], olaf)
        self.assertAlmostEqual(olaf.next_action, 1.501)

    def test_queued_revive_does_not_drain_the_preceding_interval(self):
        sim = duel()
        olaf, enemy = sim.units
        for unit in sim.units:
            unit.next_action = 10
        maximum = olaf.stat('max_hp')
        sim.later(sim.dt, lambda: sim.damage(enemy, olaf, maximum, 'true'))
        sim.step()
        self.assertAlmostEqual(olaf.hp, maximum / 9)
        for pulse in range(2, 10):
            advance(sim, sim.dt + (pulse - 1) * .1)
            self.assertAlmostEqual(olaf.hp, maximum * pulse / 9)
        advance(sim, 2)
        self.assertAlmostEqual(olaf.hp, maximum)
        sim.step()
        self.assertAlmostEqual(olaf.hp, maximum - 71.5)

    def test_burn_reduces_revival_healing_before_its_first_damage_tick(self):
        sim = duel()
        olaf, enemy = sim.units
        enemy.next_action = 10
        sim.apply_burn(enemy, olaf, .01, 3)
        sim.damage(enemy, olaf, olaf.hp, 'true')
        self.assertAlmostEqual(olaf.hp, 650 * .67 / 9)
        advance(sim, .8)
        self.assertAlmostEqual(olaf.hp, 650 * .67)
        advance(sim, 1)
        self.assertAlmostEqual(olaf.hp, 650 * .66)

    def test_only_refill_pulses_during_wound_are_reduced(self):
        sim = duel()
        olaf, enemy = sim.units
        enemy.next_action = 10
        sim.damage(enemy, olaf, olaf.hp, 'true')
        advance(sim, .15)
        sim.cc(olaf, 'wound', .35, source=enemy, magnitude=.5)
        # Pulses at .2, .3 and .4 are reduced. The one at .5 is full.
        advance(sim, .5)
        self.assertAlmostEqual(olaf.hp, 650 * 4.5 / 9)
        advance(sim, .8)
        self.assertAlmostEqual(olaf.hp, 650 * 7.5 / 9)

    def test_refill_preserves_damage_and_delays_the_next_attack(self):
        sim = duel()
        olaf, enemy = sim.units
        enemy.next_action = 10
        sim.damage(enemy, olaf, olaf.hp, 'true')
        sim.step()
        self.assertAlmostEqual(olaf.hp, 650 / 9)
        sim.damage(enemy, olaf, 35, 'true')
        advance(sim, .8)
        self.assertAlmostEqual(olaf.hp, 615)
        advance(sim, 1.5)
        self.assertFalse(any(e['kind'] in ('attack_start', 'move') for e in sim.events))
        sim.step()
        self.assertTrue(any(e['kind'] == 'move' for e in sim.events))

    def test_coarse_steps_preserve_each_refill_and_drain(self):
        for dt in (.05, .1, .17, .25):
            with self.subTest(dt=dt):
                sim = duel(dt=dt)
                olaf, enemy = sim.units
                olaf.next_action = enemy.next_action = 10
                sim.damage(enemy, olaf, olaf.hp, 'true')
                advance(sim, .5)
                self.assertAlmostEqual(olaf.hp, 650 * 6 / 9)
                advance(sim, 1.75)
                self.assertAlmostEqual(olaf.hp, 650)
                for tick in range(1, 10):
                    advance(sim, 1.5 + tick * .5)
                    self.assertAlmostEqual(olaf.hp, 650 - tick * 71.5)
                advance(sim, 6.5)
                self.assertFalse(olaf.alive)

    def test_revive_interrupts_a_pending_attack(self):
        sim = duel()
        olaf, enemy = sim.units
        olaf.pos, enemy.pos = (3, 3), (4, 3)
        enemy.next_action = 10
        sim.step()
        self.assertEqual(olaf.action_kind, 'attack')
        sim.damage(enemy, olaf, olaf.hp, 'true')
        advance(sim, 1.55)
        self.assertEqual(enemy.hp, enemy.stat('max_hp'))
        advance(sim, 2.3)
        self.assertLess(enemy.hp, enemy.stat('max_hp'))
