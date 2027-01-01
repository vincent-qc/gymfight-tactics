"""Domain sampling invariants and real Gym/PettingZoo combat propagation."""
from copy import deepcopy
import json
import random
import unittest

from env.combat import augments, domain
from env.combat.distributions import beta, categorical, draw, lognormal, particles, uniform, update

from env.combat.engine import CHAMPIONS, Combat, simulate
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


AMUMU = 'DA_Amumu19'
ARMOR = 'DA_MakeshiftArmorII'
HERO = 'DA_Sett19_HeroAugment'


class PriorTests(unittest.TestCase):
    def fight(self, priors=None, champion=AMUMU, **options):
        return Combat([[spec(champion)], [spec(champion)]], traits=False, max_time=3,
                      domain_randomization=True, priors=priors, **options)

    def test_catalog_and_unchanged_seeded_replay(self):
        defaults = domain.catalog()
        self.assertEqual(set(defaults), set(CHAMPIONS) | {k for k, r in augments.CATALOG.items() if r.get('rule')})
        self.assertEqual(defaults[AMUMU]['recovery_fraction'], beta(.5))
        self.assertEqual(defaults['DA_Varus19']['recovery_fraction'], beta(1.))
        self.assertEqual(defaults[AMUMU]['source.HealAP.1'], lognormal(450))
        self.assertEqual(defaults[ARMOR]['params.resists'], lognormal(55))
        self.assertEqual(sum('ability.cast_seconds' in row for row in defaults.values()), 7)
        self.assertEqual(domain.overrides(9, json.loads(json.dumps(defaults))), {})
        original = self.fight(seed=9).run()
        same = self.fight({AMUMU: defaults[AMUMU]}, seed=9).run()
        for key in ('events', 'survivors', 'domain_randomization'):
            self.assertEqual(original[key], same[key])

    def test_deterministic_families_are_exact_and_preserve_rng(self):
        rng = random.Random(42)
        state = rng.getstate()
        for cid, fields in domain.catalog().items():
            for field, prior in fields.items():
                with self.subTest(cid=cid, field=field):
                    if field in ('attack_unlock_fraction', 'attack_launch_fraction', 'recovery_fraction'):
                        self.assertEqual(prior['kind'], 'beta')
                    if field in ('cast_seconds', 'mana_lock_seconds', 'channel_seconds'):
                        self.assertEqual(prior['kind'], 'lognormal')
                    self.assertIn(prior['kind'], {'beta', 'lognormal', 'categorical', 'uniform'})
                    values = domain.support(prior)
                    if len(set(values)) == 1:
                        self.assertEqual(draw(prior, rng), values[0])
        self.assertEqual(rng.getstate(), state)
        for m in (0., .35, 1.):
            self.assertEqual(draw(beta(m, std=0), rng), m)
        self.assertEqual(rng.getstate(), state)

    def test_reopen_and_collapse_same_family(self):
        rng = random.Random(12)
        prior = beta(.35)
        prior['std'] = .2
        xs = [draw(prior, rng) for _ in range(5000)]
        self.assertAlmostEqual(sum(xs) / len(xs), .35, delta=.01)
        self.assertAlmostEqual(sum((x-.35)**2 for x in xs) / len(xs), .04, delta=.004)
        prior['std'] = 0.
        self.assertEqual(draw(prior, rng), .35)
        for bad in (beta(1, .1), beta(.5, .5), beta(.4, -.1), lognormal(0, .1)):
            with self.assertRaises(ValueError):
                draw(bad, rng)

    def test_movement_clock_and_ranged_gate(self):
        cid = 'DA_Ashe19'
        priors = {cid: {'step_seconds': lognormal(.35), 'ranged_chase_seconds': lognormal(.4)}}
        sim = Combat([[spec(cid, pos=[3, 0])], [spec(AMUMU, pos=[0, 1])]],
                     traits=False, domain_randomization=True, priors=priors)
        actor, opponent = sim.units
        opponent.next_action = 10.
        while sim.t < .39:
            sim.step()
        self.assertIsNone(actor.action_kind)
        while sim.t < .5 and actor.action_kind is None:
            sim.step()
        self.assertEqual(actor.action_kind, 'move')
        self.assertAlmostEqual(actor.next_action - sim.t, .35)

    def test_chase_delay_depends_on_each_copy_at_combat_start(self):
        cid = 'DA_Varus19'
        for team in (0, 1):
            boards = [[spec(cid, pos=[3, 0]), spec(cid, pos=[3, 2])],
                      [spec(AMUMU, pos=[0, 0])]]
            sim = Combat(boards[::-1] if team else boards, traits=False)
            far, near = sim.living(team)
            sim.living(1 - team)[0].next_action = 10.
            sim.step()
            self.assertEqual(far.action_kind, 'move')
            self.assertIsNone(near.action_kind)
            while sim.t < .30:
                sim.step()
            self.assertEqual(near.action_kind, 'move')

    def test_reach_bonus_is_independent_of_collision_radius(self):
        cid = 'DA_Varus19'
        for bonus, expected in ((.1, True), (0., False)):
            sim = Combat([[spec(cid, pos=[3, 0])], [spec(AMUMU, pos=[0, 3])]],
                         traits=False, domain_randomization=True,
                         priors={cid: {'ranged_reach_bonus_hex': lognormal(bonus)}})
            actor, enemy = sim.units
            self.assertEqual(sim.attack_reaches(actor, actor.pos, enemy), expected)
            self.assertEqual(sim.targeting_radius(actor), .25)

    def test_scaled_beta_respects_the_other_attack_phase(self):
        defaults = domain.catalog([AMUMU])[AMUMU]
        for field in ('attack_launch_fraction', 'attack_unlock_fraction'):
            prior = dict(defaults[field], std=.04)
            sim = self.fight({AMUMU: {field: prior}})
            self.assertTrue(prior['low'] < sim.domain[field][AMUMU] < prior['high'])
        with self.assertRaises(ValueError):
            self.fight({AMUMU: {'step_seconds': lognormal(0.)}})

    def test_radius_scales_by_star_and_respects_observed_state(self):
        first, second = spec(AMUMU, 2), spec(AMUMU)
        second['state'] = {'mechanics': {'kernel': {'targeting_radius_hex': .2}}}
        sim = Combat([[first], [second]], traits=False, domain_randomization=True,
                     priors={AMUMU: {'base_radius_hex': lognormal(.35)}})
        self.assertAlmostEqual(sim.targeting_radius(sim.units[0]), .385)
        self.assertEqual(sim.targeting_radius(sim.units[1]), .2)

    def test_discrete_tie_policy(self):
        priors = {AMUMU: {'target_tie': categorical(['seeded', 'stable'], [0, 1])}}
        sim = self.fight(priors)
        actor, enemy = sim.units
        self.assertEqual(domain.target_key(sim, actor, enemy), enemy.uid)
        self.assertEqual(sim.domain['target_tie'][AMUMU], 'stable')

    def test_default_recovery_keeps_global_modes_and_fixed_replays_separate(self):
        for mode, expected in (('normal', .5), ('half_recovery', .5), ('none', None)):
            with self.subTest(mode=mode):
                sim = Combat([[spec(AMUMU)], [spec('DA_Sett19')]], traits=False, attack_cast_lock=mode)
                actor, victim = sim.units
                timing.begin_attack(sim, actor, victim)
                event = next(e for e in sim.events if e['kind'] == 'attack_start')
                self.assertEqual(sim.domain, {})
                self.assertAlmostEqual(actor.next_action, event['action_unlock_delay'])
                self.assertAlmostEqual(actor.attack_cast_at, 0. if expected is None else
                                       (event['launch_delay'] + event['action_unlock_delay']) / 2)

    def test_recovery_fractions_release_only_casting(self):
        for fraction in (0., .25, .5, 1.):
            with self.subTest(fraction=fraction):
                sim = self.fight({AMUMU: {'recovery_fraction': beta(fraction)}}, dt=.01)
                actor, victim = sim.units
                victim.next_action = 10
                sim.step()
                event = next(e for e in sim.events if e['kind'] == 'attack_start')
                launch, unlock = event['launch_delay'], event['action_unlock_delay']
                expected = event['t'] + launch + fraction * (unlock - launch)
                self.assertAlmostEqual(actor.next_action, event['t'] + unlock)
                actor.mana = actor.stat('max_mana')
                while sim.t < 2 and not actor.casts:
                    sim.step()
                self.assertEqual((actor.attacks, actor.casts), (1, 1))
                self.assertAlmostEqual(sim.t, expected, delta=sim.dt + 1e-8)

    def test_shared_draw_is_independent_of_other_parameters_and_rng(self):
        priors = {AMUMU: {'recovery_fraction': beta(.4, .2, p0=.2, p1=.1)}}
        sim = self.fight(priors, seed=7)
        r = sim.domain['recovery_fraction'][AMUMU]
        priors[AMUMU]['stats.health'] = lognormal(1234)
        other = self.fight(priors, seed=7)
        self.assertEqual(other.domain['recovery_fraction'][AMUMU], r)
        self.assertEqual(other.domain['target_tie_salt'], sim.domain['target_tie_salt'])
        self.assertEqual(other.rng.getstate(), sim.rng.getstate())
        for actor, target in (other.units, reversed(other.units)):
            self.assertEqual(actor.base_hp, 1234)
            timing.begin_attack(other, actor, target)
            attack = other.events[-1]
            expected = (1 - r) * attack['launch_delay'] + r * attack['action_unlock_delay']
            self.assertAlmostEqual(actor.attack_cast_at, expected)
        self.assertNotEqual(sim.manifest['sha256'], other.manifest['sha256'])
        self.assertNotIn('stats.health', sim.model_config['priors'][AMUMU])

    def test_timing_priors_drive_independent_clocks(self):
        sim = self.fight({AMUMU: {'cast_seconds': lognormal(.3), 'channel_seconds': lognormal(.4),
                                   'mana_lock_seconds': lognormal(.8), 'effect_seconds': uniform(.2, .2)}})
        actor = sim.units[0]
        state = timing.begin_cast(sim, actor)
        self.assertAlmostEqual(actor.next_action, .7)
        self.assertAlmostEqual(actor.mana_locked_until, .8)
        self.assertAlmostEqual(timing.effect_delay(sim, actor, state), .2)

    def test_wave_travel_is_independent_of_first_contact_and_cast_lock(self):
        cid = 'DA_Bard19'
        field = 'wave_seconds_per_hex'
        defaults = domain.catalog([cid])[cid]
        self.assertEqual(defaults[field], lognormal(1 / 6))
        for interval in (0, .2):
            sim = Combat([[spec(cid)], [spec(), spec(pos=[3, 3])]], traits=False,
                         domain_randomization=True, priors={cid: {field: lognormal(interval)}})
            bard, front, rear = sim.units
            for actor in sim.units:
                actor.next_action = 10
            sim.invoke(bard, 'on_cast', front)
            self.assertLess(front.hp, front.stat('max_hp'))
            self.assertEqual(rear.hp == rear.stat('max_hp'), interval > 0)
            while sim.t < .6:
                sim.step()
            hits = [e['t'] for e in sim.events if e['kind'] == 'damage']
            self.assertEqual(hits, [0, round(3 * interval, 2)])
            self.assertEqual(bard.module.PLAN[field], 1 / 6)

    def test_augment_is_local_and_visible_to_later_hooks(self):
        sim = self.fight({ARMOR: {'params.resists': lognormal(77)}}, augments=[[ARMOR], []])
        self.assertEqual(sim.units[0].stat('armor') - sim.units[1].stat('armor'), 77)
        self.assertEqual(next(augments.selections(sim, 0))[1]['resists'], 77)
        self.assertEqual(augments.CATALOG[ARMOR]['rule']['params']['resists'], 55)

    def test_hero_and_explicit_ability_context(self):
        priors = {HERO: {'ability.effect_seconds': uniform(.123, .123), 'stats.health': lognormal(1111)}}
        sim = self.fight(priors, 'DA_Sett19', augments=[[HERO], []])
        self.assertEqual(sim.units[0].base_hp, 1111)
        self.assertAlmostEqual(timing.effect_delay(sim, sim.units[0]), .123)
        selection = {'id': HERO, 'state': {'ability': {'effect_seconds': .321}}}
        sim = self.fight(priors, 'DA_Sett19', augments=[[selection], []])
        self.assertAlmostEqual(timing.effect_delay(sim, sim.units[0]), .321)

    def test_prior_families_and_grid_update(self):
        rng = random.Random(5)
        state = rng.getstate()
        self.assertEqual(draw(lognormal(0), rng), 0)
        self.assertEqual(rng.getstate(), state)
        values = [draw(beta(.5, .2, p0=.25, p1=.25), rng) for _ in range(500)]
        self.assertTrue(90 < values.count(0) < 160)
        self.assertTrue(90 < values.count(1) < 160)
        self.assertTrue(all(0 <= v <= 1 for v in values))
        self.assertTrue(all(draw(lognormal(.1, .2), rng) > 0 for _ in range(50)))
        grid = particles(beta(.5, .2), 100, seed=11)
        self.assertEqual(grid, particles(beta(.5, .2), 100, seed=11))
        posterior = update(grid, [1 - r for r in grid['values']])
        def mean(dist):
            return sum(x*w for x, w in zip(dist['values'], dist['weights']))
        self.assertLess(mean(posterior), mean(grid))
        prior = categorical([0., .5, 1.], [1, 1, 1])
        posterior = update(prior, [.1, .3, .6])
        self.assertEqual(posterior['weights'], [.1, .3, .6])
        self.assertEqual(prior['weights'], [1, 1, 1])
        self.assertEqual(draw(update(posterior, [0, 1, 0]), rng), .5)
        with self.assertRaises(ValueError):
            update(prior, [0, 0, 0])

    def test_bad_priors_fail_before_sampling(self):
        for field, dist in [('recovery_fraction', beta(.5, .25, p0=.9, p1=.2)),
                            ('recovery_fraction', categorical([0, 2], [1, 0])),
                            ('recovery_fraction', lognormal(.5, .1)),
                            ('attack_unlock_fraction', beta(.4)),
                            ('effect_seconds', lognormal(float('nan'))),
                            ('stats.attack_speed', lognormal(0)), ('source.HealAP.1', lognormal(1)),
                            ('typo', lognormal(10))]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.fight({AMUMU: {field: dist}})
        with self.assertRaises(ValueError):
            self.fight({AMUMU: {'recovery_fraction': beta(.3)}}, attack_cast_lock='none')

    def test_monte_carlo_case_round_trip(self):
        from training.monte_carlo import run_case
        case = dict(boards=[[spec(AMUMU)], [spec()]], domain_randomization=True,
                    priors={AMUMU: {'recovery_fraction': beta(.5, .25, p0=.2, p1=.2)}})
        report = run_case(case, iterations=2)
        self.assertEqual(report['settings']['priors'], case['priors'])
        self.assertEqual(report, run_case(json.loads(json.dumps(case)), iterations=2))

    def test_training_replay_propagation(self):
        for factory in (TFTEnv, raw_env):
            priors = {AMUMU: {'recovery_fraction': beta(.4, .2)}}
            env = factory(priors=deepcopy(priors))
            self.addCleanup(env.close)
            env.reset(seed=3)
            result = env.game.fight(*env.game.players[:2])
            self.assertEqual(result['model_manifest']['config']['priors'], priors)


if __name__ == '__main__':
    unittest.main()
