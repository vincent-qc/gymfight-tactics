"""Domain sampling invariants and real Gym/PettingZoo combat propagation."""
from copy import deepcopy
import unittest

from env.combat.engine import Combat, simulate
from env.combat import timing, reference
from env.game.gym import TFTEnv
from env.game.pettingzoo import raw_env
from env.tests.test_combat import spec


class DomainTests(unittest.TestCase):
    def combat(self, champion='DA_Garen19', seed=3, enabled=True):
        return Combat([[spec(champion)], [spec(champion)]], seed=seed,
                      traits=False, max_time=4, dt=.01,
                      domain_randomization=enabled)

    def test_seeded_shared_parameters_preserve_sources_stats_and_rng(self):
        a = self.combat()
        b = self.combat()
        baseline = self.combat(enabled=False)
        other = self.combat(seed=4)
        self.assertEqual(a.domain, b.domain)
        self.assertNotEqual(a.domain, other.domain)
        self.assertEqual(a.rng.getstate(), baseline.rng.getstate())
        original_plan = deepcopy(a.units[0].module.PLAN)
        original_sources = deepcopy(timing.PROFILES)
        for unit, fixed in zip(a.units, baseline.units):
            self.assertEqual(unit.stats, fixed.stats)
            self.assertEqual(unit.module.PLAN, original_plan)
            delay = timing.effect_delay(a, unit)
            self.assertEqual(delay, a.domain['effect_seconds'][unit.cid])
            self.assertGreaterEqual(delay, 1.75 * .8)
            self.assertLessEqual(delay, 1.75 * 1.2)
        samples = deepcopy(a.domain)
        result = a.run()
        self.assertEqual(a.domain, samples)
        self.assertEqual(result['domain_randomization']['parameters'], samples)
        self.assertEqual(a.units[0].module.PLAN, original_plan)
        self.assertEqual(timing.PROFILES, original_sources)
        self.assertEqual(result, b.run())

    def test_off_is_baseline_and_unknown_delay_changes_actual_effect_event(self):
        boards = [[spec('DA_Garen19')], [spec('DA_Alistar19', 3)]]
        self.assertEqual(simulate(boards, seed=5),
                         simulate(boards, seed=5, domain_randomization=False))
        sim = Combat(boards, seed=3, traits=False, max_time=4,
                     dt=.01, domain_randomization=True)
        actor, enemy = sim.units
        actor.mana = actor.stat('max_mana')
        enemy.next_action = 1000
        delay = timing.effect_delay(sim, actor)
        self.assertNotEqual(delay, actor.module.PLAN['cast_seconds'])
        result = sim.run()
        cast = next(e for e in result['events'] if e['kind'] == 'cast')
        effect = next(e for e in result['events'] if e['kind'] == 'cast_effect')
        self.assertAlmostEqual(effect['t'] - cast['t'], delay, delta=sim.dt + 1e-8)

    def test_reported_timing_and_attack_period_are_fixed(self):
        sim = self.combat('DA_19_Ahri')
        actor, target = sim.units
        plan = actor.module.PLAN
        self.assertNotIn(actor.cid, sim.domain['effect_seconds'])
        state = timing.begin_cast(sim, actor)
        self.assertEqual(actor.next_action, plan['cast_seconds'] + plan['channel_seconds'])
        self.assertEqual(actor.mana_locked_until, plan['mana_lock_seconds'])
        self.assertEqual(timing.effect_delay(sim, actor, state), plan['effect_seconds'])
        timing.begin_attack(sim, actor, target)
        event = sim.events[-1]
        period = 1 / sim.attack_speed(actor)
        self.assertEqual(event['attack_period'], period)
        self.assertEqual(event['launch_delay'], period * timing.PROFILES[actor.cid]['cast']['attackLaunchFraction'])

    def test_missing_windup_and_cast_curves_respect_bounds(self):
        jhin = self.combat('DA_Jhin19')
        timing.begin_attack(jhin, *jhin.units)
        event = jhin.events[-1]
        self.assertGreaterEqual(event['launch_delay'] / event['attack_period'], .1)
        self.assertLessEqual(event['launch_delay'] / event['attack_period'], .3)
        for cid in reference.POLICY['cast_speed']:
            sim = self.combat(cid)
            unit = sim.units[0]
            profile = reference.POLICY['cast_speed'][cid]
            base = unit.module.PLAN['cast_seconds']
            lower = profile['minimum_animation_seconds'] / base
            for speed, expected in ((profile['reference_attack_speed'], 1.), (5., lower)):
                unit.stats['as'] = speed
                self.assertAlmostEqual(reference.cast_scale(sim, unit), expected)
            unit.stats['as'] = profile['reference_attack_speed'] * 1.25
            self.assertTrue(lower < reference.cast_scale(sim, unit) < 1.)
            fixed = self.combat(cid, enabled=False)
            fixed.units[0].stats['as'] = unit.stats['as']
            self.assertNotEqual(reference.cast_scale(sim, unit), reference.cast_scale(fixed, fixed.units[0]))

    def test_target_ties_vary_but_known_priorities_stay_fixed(self):
        boards = [[spec()], [spec('DA_Alistar19', pos=[0, 2]), spec('DA_Alistar19', pos=[0, 4])]]
        choices = set()
        for seed in range(12):
            sim = Combat(boards, seed=seed, traits=False, domain_randomization=True)
            actor, first, second = sim.units
            first.pos, second.pos = (4, 3), (3, 4)
            choices.add(sim.nearest(actor, role_priority=True)[0].uid)
            self.assertEqual(sim.nearest(actor, role_priority=True), sim.nearest(actor, role_priority=True))
            first.definition['role_source'] = 'Assassin'
            self.assertIs(sim.nearest(actor, role_priority=True)[0], second)
            second.pos = (7, 0)
            self.assertIs(sim.nearest(actor, role_priority=True)[0], first)
        self.assertEqual(choices, {'1:0', '1:1'})

    def test_both_interfaces_default_on_and_off_reach_pve_and_pvp(self):
        for factory in (TFTEnv, raw_env):
            for enabled in (True, False):
                with self.subTest(interface=factory.__name__, enabled=enabled):
                    world = factory() if enabled else factory(domain_randomization=False)
                    world.reset(seed=7)
                    self.assertIs(world.game.domain_randomization, enabled)
                    if isinstance(world, TFTEnv):
                        world.step(world.action_id({'type': 'end'}))
                    else:
                        for _ in range(8):
                            world.step(world.action_id({'type': 'end'}))
                    self.assertTrue(world.combat_replays())
                    for fight in world.combat_replays():
                        self.assertTrue(fight['pve'])
                        self.assertIs(fight['replay']['domain_randomization']['enabled'], enabled)
                    saved = world.get_state()
                    replay = world.game.fight(*world.game.players[:2])
                    self.assertIs(replay['domain_randomization']['enabled'], enabled)
                    self.assertEqual(bool(replay['domain_randomization']['parameters']), enabled)
                    world.set_state(saved)
                    self.assertEqual(replay, world.game.fight(*world.game.players[:2]))
                    world.close()

    def test_flag_rejects_non_booleans(self):
        for value in (1, 'false', None):
            with self.assertRaises(ValueError):
                self.combat(enabled=value)
            for factory in (TFTEnv, raw_env):
                with self.assertRaises(ValueError):
                    factory(domain_randomization=value).reset(seed=7)


if __name__ == '__main__':
    unittest.main()
